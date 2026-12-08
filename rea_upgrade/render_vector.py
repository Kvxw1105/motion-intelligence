"""Rasterize the editable vector parameter project, independently of input pixels."""
import argparse, json, hashlib
from pathlib import Path
import cv2
import numpy as np
from .inverse import curve


def frame_at(spec, seconds):
    w,h=spec['size']; n=spec['frame_count']; f=float(np.clip(seconds*spec['fps'],0,n-1)); t=f/max(1,n-1)
    im=np.full((h,w,3),spec['background_rgb'][::-1],np.uint8)
    for o in spec['objects']:
        if not any(a<=f<b for a,b in o['visible_frame_runs']):continue
        def v(k):
            c=o['channels'][k];return float(curve(c['kind'],c['params'],[t])[0])
        pts=cv2.boxPoints(((v('x'),v('y')),(v('width'),v('height')),v('angle')))
        cv2.fillConvexPoly(im,np.rint(pts).astype('int32'),o['rgb'][::-1])
    return im


def render(folder,out):
    spec=json.loads((Path(folder)/'animation.json').read_text()); w,h=spec['size']; hz=spec['fps']; n=spec['frame_count']
    if not 1<=n<=600 or not 1<=hz<=30 or w*h>640*480:raise ValueError('render exceeds bounded profile')
    a=frame_at(spec,n//2/hz);frame_at(spec,(n-1)/hz);b=frame_at(spec,n//2/hz)
    if not np.array_equal(a,b):raise RuntimeError('seek is not deterministic')
    writer=cv2.VideoWriter(str(out),cv2.VideoWriter_fourcc(*'mp4v'),hz,(w,h))
    if not writer.isOpened():raise RuntimeError('MP4 writer failed')
    try:
        for i in range(n):writer.write(frame_at(spec,i/hz))
    finally:writer.release()
    return {'frames':n,'fps':hz,'seek_deterministic':True,'sha256':hashlib.sha256(Path(out).read_bytes()).hexdigest()}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('output');a=p.parse_args();print(json.dumps(render(a.folder,a.output)))
