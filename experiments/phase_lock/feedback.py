"""Observe only visible features in decoded pixels. No call to Scene, no beat times."""
from __future__ import annotations

import hashlib
import math
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

TAU = 2 * math.pi


def centroid(mask):
    count, _, stats, centres = cv.connectedComponentsWithStats(mask.astype('uint8'))
    if count <= 1:
        raise ValueError('no pigment')
    sizes = stats[1:, cv.CC_STAT_AREA]
    j = int(sizes.argmax())
    if sizes[j] < 64 or (len(sizes)>1 and np.partition(sizes,-2)[-2] > sizes[j]*.3):
        raise ValueError('missing/ambiguous feature')
    return centres[j+1]


def pixels(path):
    cap = cv.VideoCapture(str(path))
    driver, follower, seam = [], [], []
    first = prev = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        im = cv.resize(frame,(480,640),interpolation=cv.INTER_AREA)
        b,g,r = [u.astype(np.int16) for u in cv.split(im)]
        p = centroid((g-r>47) & (b-r>56) & (g>158) & (b>176))
        q = centroid((r-g>82) & (r>125) & (b>g+12))
        # Visually identifiable thorax, orthographic elliptical orbit, ruby seed.
        x, y = (p + .25 - [240,188]) / [114.5,85]
        u, v = (q + .25 - [240,432.5]) / 81.5
        if abs(np.hypot(x,y)-1)>.04 or abs(np.hypot(u,v)-1)>.05:
            raise ValueError('feature outside calibrated support')
        driver.append(math.atan2(x,-y))
        follower.append(math.atan2(u,-v))
        patch = im[370:575].copy()
        if prev is None:
            first = patch
        else:
            seam.append(cv.absdiff(prev,patch).mean())
        prev = patch
    cap.release()
    if first is None:
        raise ValueError('empty stream')
    seam.append(cv.absdiff(prev, first).mean())
    return np.unwrap(driver), np.unwrap(follower), np.asarray(seam)


def expected_from_orbit(driver, half_span):
    phase = driver / TAU
    k = np.floor(phase)
    a = float(half_span)*TAU
    s = np.clip((phase-k-.5)*TAU, -a, a)
    ratio = np.cos(a)
    angle = np.arctan2(ratio*np.sin(s),1-ratio*np.cos(s))
    return (k + .5 + angle/(np.pi-2*a)) * TAU/4


def diagnose(driver, follower, half_span, limit=12):
    """A single cyclic lag is the ONLY authorized fault model."""
    if len(driver) != len(follower) or len(driver)<200:
        return {'decision':'reject','reason':'incomplete'}
    if not np.all(np.isfinite(driver)) or not np.all(np.isfinite(follower)):
        return {'decision':'reject','reason':'nonfinite'}
    if not np.all(np.diff(driver)>0) or abs((driver[-1]-driver[0])/TAU-4)>.08:
        return {'decision':'reject','reason':'unsupported_driver'}
    if abs((follower[-1]-follower[0])/TAU - 1)>.06:
        return {'decision':'reject','reason':'frozen_reverse_or_incomplete'}
    ref = expected_from_orbit(driver,half_span)
    def errors(lag):
        return np.rad2deg(np.angle(np.exp(1j*(follower - np.roll(ref,lag)))))
    lags = np.arange(-limit,limit+1)
    e = np.array([errors(lag) for lag in lags])
    # Demand the SAME lag for all four passes. Never "improve" a locally
    # damaged pass by retiming the others. Include the seam in the check.
    closest = [int(np.argmin(abs(driver-(i+.5)*TAU))) for i in range(4)]
    per_pass = [int(lags[np.argmin(np.mean(e[:,j-16:j+17]**2,axis=1))]) for j in closest]
    best = int(np.argmin(np.mean(e*e,axis=1)))
    lag = int(lags[best])
    max_err = float(np.max(abs(e[best])))
    if len(set(per_pass+[lag]))>1 or max_err>2.0 or abs(lag)==limit:
        return {'decision':'reject','reason':'not_a_global_delay','local_lags':per_pass}
    return dict(decision='pass' if lag==0 else 'retime', detected_lag_frames=lag,
                fitted_max_deg=round(max_err,4),
                observed_max_deg=round(float(np.max(abs(errors(0)))),4),
                observed_mae_deg=round(float(np.mean(abs(errors(0)))),4),
                contact_centres=closest, local_lags=per_pass,
                follower_turns=round(float((follower[-1]-follower[0])/TAU),5))


def inspect(path, half_span):
    result = {'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}
    try:
        d,f,seam = pixels(path)
        result.update(diagnose(d,f,half_span), frames=len(d),
                      lower_mean_delta_at_loop=round(float(seam[-1]),4),
                      adjacent_delta=round(float(np.median(seam[[-2,0]])),4))
    except ValueError as e:
        result.update(decision='reject', reason=str(e))
    return result


if __name__ == '__main__':
    import json
    cv.setNumThreads(1)
    print(json.dumps(inspect(sys.argv[1], json.loads(Path(sys.argv[2]).read_text())['half_contact_turns']),indent=2))
