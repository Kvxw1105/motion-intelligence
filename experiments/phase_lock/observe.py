"""A calibrated source adapter, not a detector of arbitrary mechanics.
Run: python observe.py SOURCE.webm FEATHER.gif OUTPUT_DIRECTORY
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageSequence
from scipy.interpolate import PchipInterpolator

WEBM = '0236fd48cb76020c751f7d01e20e3831acca781a182b2b938aaa8827b2147d99'
BIRD = '88e0eaea56d8902cd3740af5c2c413ec53d5e26b9b71cef5ca0e79f1f348722c'
N = 72
# Visible holes and casing on the six pilot frames. Origin at pixel centre,
# screen coordinates increase right/down. Units: native px, degrees, frame.
DRIVER, FOLLOWER = 425.5 + 425.5j, 895 + 425.5j
Y, X = np.ogrid[:852, :1280]
POS = X + 1j * Y
DIST, RAD = np.abs(POS - DRIVER), np.abs(POS - FOLLOWER)
RIGHT = X >= FOLLOWER.real
ANNULUS = RIGHT & (RAD > 143) & (RAD < 205)
BASIS = np.exp(4j * np.angle(POS[ANNULUS] - FOLLOWER))


def check_hash(path, expected):
    if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
        raise ValueError('source digest mismatch; do not silently recalibrate')


def measure(frame):
    """Pin via colour and distance. Follower via chroma harmonic modulo 90°."""
    b, g, r = map(np.int16, cv.split(frame))
    pin = POS[(DIST > 267) & (r > b + 90) & (r > g + 65)]
    blue = ((b > r + 70) & (b > g + 28))[ANNULUS]
    if len(pin) < 3500 or blue.sum() < 1000:
        raise ValueError('missing driver or follower')
    moment = BASIS[blue].mean()
    if abs(moment) < .12:
        raise ValueError('ambiguous fourfold orientation')
    return pin.mean() - DRIVER, np.angle(moment, deg=True) / 4


def edge_ref(frame):
    """Evaluation ONLY. Independent luma line detector, no pin colour or H4 pose."""
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    edges = cv.Canny(gray, 48, 145)
    edges[~(RIGHT & (RAD > 102) & (RAD < 277))] = 0
    lines = cv.HoughLinesP(edges, 1, np.pi / 1440, 36,
                           minLineLength=54, maxLineGap=5)
    vectors = []
    if lines is not None:
        for x, y, u, v in lines[:, 0]:
            a = complex(x, y) - FOLLOWER
            d = complex(u - x, v - y)
            # Long straight edges at the slot half-width, not casing arcs.
            if 39 < abs((a * d.conjugate()).imag) / abs(d) < 58:
                vectors.append(-np.exp(4j * np.angle(d)) * abs(d))
    if len(vectors) < 2:
        raise ValueError('edge evaluator underconstrained')
    return np.angle(sum(vectors), deg=True) / 4


def unwrap(x):
    return np.rad2deg(np.unwrap(np.deg2rad(np.asarray(x) * 4))) / 4


def closest(pin4, initial):
    """One (known) CCW revolution per source loop; infer phase from four probes."""
    z = np.asarray(pin4) * np.exp(2j * np.pi * np.asarray(initial) / N)
    if abs(z.mean()) < .97 * np.mean(np.abs(z)):
        raise ValueError('driver violates circular uniform prior')
    return np.angle(z.mean()) * N / (2 * np.pi) % N, abs(z.mean()) / abs(FOLLOWER - DRIVER)


def schedules(start, centre):
    first = (start + np.arange(4) * 18) % N
    active = []
    for d in [-2, 2, -5, 5]:
        k = round(centre + d)
        for j in (0, 1, -1, 2, -2):
            f = int((k + j) % N)
            if f not in first and f not in active:
                active.append(f)
                break
    return {name: sorted(int(i % N) for i in [*first, *extra])
            for name, extra in [('grid', first + 9),
                                ('stagger', first + [4, 14, 4, 14]),
                                ('contact', active)]}


def infer(indices, measured):
    """All arms use the same circular lift and shape-preserving interpolator."""
    idx = np.asarray(indices)
    x = np.hstack((idx - N, idx, idx + N))
    y = unwrap(list(measured) * 3)
    curve = PchipInterpolator(x, y)(np.arange(N + 1))
    return curve - curve[0]


def pin_model(phase, ratio):
    """Analytic counterexample: no extra probes. Ideal external pin/slot law."""
    a = np.arccos(ratio)
    theta = np.clip(np.asarray(phase) * (2 * np.pi), -a, a)
    return np.rad2deg(np.arctan2(ratio * np.sin(theta), 1 - ratio * np.cos(theta)) + np.pi/2 - a)


def trial(read, start):
    first = (start + np.arange(4) * 18) % N
    centre, ratio = closest([read(i)[0] for i in first], first)
    plans = schedules(start, centre)
    rows = {}
    for name, idx in plans.items():
        rows[name] = infer(idx, [read(i)[1] for i in idx])
    rows['geometry4'] = pin_model((np.arange(N + 1) - centre) / N, ratio)
    return plans, rows, centre, ratio


def report(rows, truth):
    result = []
    for i, (plans, trajectories, centre, ratio) in enumerate(rows):
        held = sorted(set(range(N)).difference(*plans.values()))
        metrics = {}
        for name, y in trajectories.items():
            err = np.abs(y[held] - truth[held])
            metrics[name] = dict(mae=round(float(err.mean()), 4),
                                 max_abs=round(float(err.max()), 4),
                                 signed_turn=round(float(y[-1] - y[0]), 4))
        result.append(dict(offset=i, observations=plans, contact_frame=round(float(centre), 4),
                           radius_ratio=round(float(ratio), 7), common_holdout=held,
                           metrics_deg=metrics))
    summary = {}
    for name in rows[0][1]:
        ds = [r['metrics_deg'][name] for r in result]
        summary[name] = dict(correct_signed_quarter=sum(abs(d['signed_turn'] - 90) < 1 for d in ds),
                             mean_of_mae_deg=round(float(np.mean([d['mae'] for d in ds])), 4),
                             worst_error_deg=max(d['max_abs'] for d in ds))
    return dict(summary=summary, offsets=result)


def lift_proxy(path):
    """Monochrome photographic study: local brightness envelope, not wing pose."""
    # Body near y=385. Ignore edges, title strip, and head; suppress fine grid.
    values = []
    with Image.open(path) as gif:
        for f in ImageSequence.Iterator(gif):
            crop = np.asarray(f.convert('L'))[25:716, 87:486]
            smooth = cv.GaussianBlur(crop, (21, 21), 5)
            y, _ = np.where(smooth > np.median(smooth) + 44)
            if len(y) < 600:
                raise ValueError('no wing signal')
            lo, hi = np.percentile(y, (3, 97))
            values.append(float(360 - (lo + hi)/2))
    return np.asarray(values)


def controls(rows, read, truth):
    """Separate post-hoc controls. Prior-assisted interpolation gets sign AND step."""
    extra = []
    for i,(plans, trajectories, centre, ratio) in enumerate(rows):
        held = sorted(set(range(N)).difference(*plans.values()))
        idx = np.asarray(plans['grid'])
        pred = trajectories['geometry4']
        chroma = np.asarray([read(j)[1] for j in idx])
        # Resolve sign and turn with known positive quarter-step & contact centre.
        ref = np.clip((idx-centre)/18+.5,0,1)*90
        guided = chroma + 90*np.rint((ref-chroma)/90)
        y = PchipInterpolator(np.r_[idx-N,idx,idx+N],
                              np.r_[guided-90,guided,guided+90])(np.arange(N+1))
        mae = float(np.mean(abs((y-y[0])[held]-truth[held])))
        # Counterfactuals alter observations, not decoded source images. The
        # driver measurements and its geometric prediction remain untouched.
        mx = {}
        for label, sample in [('unchanged',lambda j: read(j)[1]),
                              ('frozen',lambda j: read(0)[1]),
                              ('reversed',lambda j: -read(j)[1]),
                              ('late_3',lambda j: read((j-3)%N)[1])]:
            err = [abs((sample(j)-pred[j]+45)%90-45) for j in plans['contact']]
            mx[label] = round(float(max(err)),4)
        extra.append(dict(offset=i,known_signed_step_grid_mae_deg=round(mae,4),
                          geometry_probe_peak_deg=mx))
    return dict(offsets=extra,
                known_signed_step_grid_mae_deg=round(float(np.mean(
                    [x['known_signed_step_grid_mae_deg'] for x in extra])),4),
                rejected_at_2deg={label: sum(x['geometry_probe_peak_deg'][label]>2
                                            for x in extra)
                                  for label in extra[0]['geometry_probe_peak_deg']})


def compile_score(data):
    """One source-calibrated motion contract, plus separate art direction."""
    if data['controls']['offsets'][0]['geometry_probe_peak_deg']['unchanged']>2:
        raise ValueError('geometric forecast contradicted')
    ratio = data['offsets'][0]['radius_ratio']
    b = np.asarray(data['wing_brightness_px'],float)
    b -= b.mean()
    if np.max(abs(b))<1:
        raise ValueError('no wing movement')
    return dict(beats_frames=[102,88,68,102],
                half_contact_turns=round(math.acos(ratio)/(2*math.pi),7),
                wing_lift=(b/max(abs(b))).round(5).tolist())


def run(video, bird, target):
    check_hash(video, WEBM)
    check_hash(bird, BIRD)
    cap = cv.VideoCapture(str(video))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    if len(frames) != N:
        raise ValueError('incomplete decode')
    # Cache is a speedup across replay offsets only. No truth used by a trial.
    from functools import lru_cache
    read = lru_cache(maxsize=N)(lambda i: measure(frames[i]))
    rows = [trial(read, offset) for offset in range(18)]
    truth = unwrap([edge_ref(f) for f in frames + frames[:1]])
    truth -= truth[0]
    data = report(rows, truth)
    lift = lift_proxy(bird)
    data['controls'] = controls(rows,read,truth)
    data.update(source=WEBM, edge_truth_deg=truth.round(4).tolist(),
                wing_brightness_px=lift.round(2).tolist(), bird=BIRD)
    target = Path(target)
    target.mkdir(parents=True, exist_ok=True)
    (target / 'comparison.json').write_text(json.dumps(data, indent=2) + '\n')
    (target / 'score.json').write_text(json.dumps(compile_score(data), indent=2) + '\n')
    print(json.dumps(data['summary'], indent=2))
    print('lift', np.round(lift, 1))
    print('edge', np.round(truth, 2))
    return data


if __name__ == '__main__':
    cv.setNumThreads(1)
    run(*sys.argv[1:])
