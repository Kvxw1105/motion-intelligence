"""Independent vector renderer: no source video or texture pixels are read."""
import argparse,json
from pathlib import Path
import cv2
import numpy as np
from .spatial_layers import evaluate


def frame_at(scene,t):
    w,h=scene['size'];i=np.clip(t*scene['fps'],0,scene['frame_count']-1);M=evaluate(scene['camera_keys'],i).reshape(2,3);scale=np.linalg.norm(M[:,0]);bg=scene['background'];im=np.full((h,w,3),bg['fill'],np.uint8)
    def disk(x,y,r,rgb):
        p=M[:,:2]@np.array([x,y])+M[:,2];cv2.circle(im,tuple(np.rint(p*16).astype(int)),round(r*scale*16),tuple(map(int,rgb[::-1])),-1,cv2.LINE_AA,shift=4)
    for x,y,r,c in bg['marks']:disk(x,y,r,[c]*3)
    by={o['id']:o for o in scene['objects']}
    for id in scene['layer_order']:
        o=by[id];x,y=evaluate(o['local_keys'],i);disk(x,y,o['radius'],o['rgb'])
    return im


def render(project,out):
    scene=json.loads((Path(project)/'layers.json').read_text());w,h=scene['size'];fps=scene['fps'];writer=cv2.VideoWriter(str(out),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
    if not writer.isOpened():raise RuntimeError('video writer failed')
    try:
        for i in range(scene['frame_count']):writer.write(frame_at(scene,i/fps))
    finally:writer.release()
    return scene['frame_count']


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('project');p.add_argument('--out',required=True);a=p.parse_args();render(a.project,a.out)
