"""Colour evidence -> measured delay -> patch one editable parameter -> verify."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv

from feedback import inspect
from garden import Scene, FPS, encode
from score import compose, attach, verify_audio


def close(recipe, target, initial_delay):
    target = Path(target)
    target.mkdir(exist_ok=True, parents=True)
    config = json.loads(Path(recipe).read_text())
    scene = Scene(config)
    half = config['half_contact_turns']
    initial = target/'offset.mp4'
    encode(scene,initial,initial_delay)
    before = inspect(initial,half)
    if before['decision']=='reject' or before['frames']!=scene.total:
        raise ValueError(f'No valid single-delay correction: {before}')
    patch = -before['detected_lag_frames']
    fixed = initial_delay + patch
    trace = dict(recipe_sha256=hashlib.sha256(Path(recipe).read_bytes()).hexdigest(),
                 input_delay=initial_delay,before=before,patch_frames=patch,revised_delay=fixed)
    (target/'repair.json').write_text(json.dumps(trace,indent=2)+'\n')
    video = target/'retimed.mp4'
    encode(scene,video,fixed)
    compose(config['beats_frames'],FPS,target/'garden.wav')
    final = target/'Night-Pollination.mp4'
    attach(video,target/'garden.wav',final)
    after = inspect(final,half)
    if after['decision']!='pass' or after['frames']!=scene.total:
        raise ValueError(f'New encode failed temporal contract: {after}')
    audio = verify_audio(final,after['contact_centres'],FPS,scene.total)
    trace.update(after=after,audio=audio)
    (target/'repair.json').write_text(json.dumps(trace,indent=2)+'\n')
    return trace


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('recipe')
    parser.add_argument('target')
    parser.add_argument('--delay',type=int,default=7)
    opts = parser.parse_args()
    cv.setNumThreads(1)
    print(json.dumps(close(opts.recipe,opts.target,opts.delay),indent=2))
