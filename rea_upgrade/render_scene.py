"""Render editable scene keyframes at absolute time; never read reference pixels."""
import argparse,json
from pathlib import Path
import cv2
import numpy as np


def frame_at(spec,seconds):
    w,h=spec['size'];f=np.clip(seconds*spec['fps'],0,spec['frame_count']-1);im=np.full((h,w,3),spec['background_rgb'][::-1],np.uint8)
    for o in spec['objects']:
        for s in o['segments']:
            if not s['start']<=f<s['end']:continue
            k=np.array(s['keyframes']);x,y,a,b,ang=[np.interp(f,k[:,0],k[:,i]) for i in range(1,6)];c=s['rgb'][::-1]
            if s['shape']=='circle':cv2.circle(im,(round(x),round(y)),round((a+b)/4),c,-1)
            elif s['shape']=='rectangle':cv2.fillConvexPoly(im,np.rint(cv2.boxPoints(((x,y),(a,b),ang))).astype(np.int32),c)
            else:raise ValueError('unresolved geometry')
    return im


def render(folder,out):
    spec=json.loads((Path(folder)/'scene.json').read_text());w,h=spec['size'];hz=spec['fps'];n=spec['frame_count']
    if not 1<=n<=600 or not 1<=hz<=30 or w*h>640*480:raise ValueError('bounded render')
    a=frame_at(spec,n//2/hz);frame_at(spec,0);assert np.array_equal(a,frame_at(spec,n//2/hz))
    writer=cv2.VideoWriter(str(out),cv2.VideoWriter_fourcc(*'mp4v'),hz,(w,h))
    if not writer.isOpened():raise RuntimeError('writer failed')
    try:
        for i in range(n):writer.write(frame_at(spec,i/hz))
    finally:writer.release()
    return n

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('output');a=p.parse_args();print(render(a.folder,a.output))
