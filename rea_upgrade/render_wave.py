"""Source-independent parametric rendering for the discovered wave recipe."""
from __future__ import annotations
import argparse, json, subprocess
from pathlib import Path
import cv2
import numpy as np
from .open_world import wave, chroma_mask, curve_samples
from .metrics import frames, probe


def render_at(ir,t,theme='plot'):
    if ir.get('status')!='candidate' or ir.get('mechanism')!='traveling_wave': raise ValueError('unknown mechanism: no automatic render')
    if theme not in ('plot','signal'): raise ValueError('unknown theme')
    w,h=ir['canvas']; p=ir['parameters']; lo,hi=p['x_domain']; q=[p[k] for k in ('center_y','amplitude_px','radians_per_domain','radians_per_second','phase_rad')]
    if not np.all(np.isfinite(q+[lo,hi,t])) or not 0<=lo<hi<w: raise ValueError('invalid geometry')
    bg=(255,255,255) if theme=='plot' else (32,38,34); ink=(35,35,35) if theme=='plot' else (190,208,202)
    col=tuple(ir['color_bgr']) if theme=='plot' else (100,205,239)
    im=np.full((h,w,3),bg,np.uint8)
    if theme=='plot' and ir.get('axis_box_candidate'):
        x0,y0,x1,y1=ir['axis_box_candidate']; cv2.rectangle(im,(x0,y0),(x1,y1),ink,1,cv2.LINE_AA)
        # Numeric tick labels are deliberately omitted: no OCR-derived axis values.
        for x in np.linspace(lo,hi,7): cv2.line(im,(round(x),y1),(round(x),y1+4),ink,1,cv2.LINE_AA)
        for y in np.linspace(q[0]-q[1],q[0]+q[1],9): cv2.line(im,(x0-4,round(y)),(x0,round(y)),ink,1,cv2.LINE_AA)
    if theme=='signal':
        cv2.putText(im,'SIGNAL FIELD / 01',(18,24),cv2.FONT_HERSHEY_SIMPLEX,.52,ink,1,cv2.LINE_AA)
        for y in np.linspace(q[0]-q[1],q[0]+q[1],5): cv2.line(im,(round(lo),round(y)),(round(hi),round(y)),(53,66,60),1,cv2.LINE_AA)
        cv2.putText(im,'PHASE STUDY  /  EDITABLE WAVE',(18,h-15),cv2.FONT_HERSHEY_SIMPLEX,.4,ink,1,cv2.LINE_AA)
    u=np.linspace(0,1,max(200,round(hi-lo)*2)); y=wave(q,u,t); x=lo+u*(hi-lo)
    pts=np.round(np.column_stack([x,y])*16).astype(np.int32); cv2.polylines(im,[pts],False,col,2,cv2.LINE_AA,shift=4)
    if theme=='signal':
        i=len(pts)//2; cv2.circle(im,tuple(np.round(pts[i]/16).astype(int)),5,col,1,cv2.LINE_AA)
    return im


def render(ir,out,theme='plot'):
    w,h=ir['canvas']; hz=ir['fps']; n=ir['frame_count']; out=Path(out)
    if out.exists(): raise FileExistsError(out)
    if not 1<=hz<=30 or not 1<=n<=360 or min(w,h)<16 or max(w,h)>960: raise ValueError('invalid render limits')
    p=subprocess.Popen(['ffmpeg','-v','error','-nostdin','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(hz),'-i','pipe:0','-an','-c:v','libx264','-pix_fmt','yuv420p','-crf','17',str(out)],stdin=subprocess.PIPE)
    try:
        for i in range(n): p.stdin.write(render_at(ir,i/hz,theme).tobytes())
        p.stdin.close()
        if p.wait(timeout=30): raise RuntimeError('encoder failed')
    finally:
        if p.poll() is None: p.kill(); p.wait()
    return out


def compare_foreground(ref,cand,ir):
    w,h=ir['canvas']; hz=ir['fps']; n=ir['frame_count']; rows=[]
    for a,b in zip(frames(ref,w,h,hz,n,True),frames(cand,w,h,hz,n,True)):
        ma,mb=chroma_mask(a),chroma_mask(b)
        # Nearest-pixel distances both directions; no reward for white background.
        if not ma.any() or not mb.any(): raise ValueError('missing foreground')
        da=cv2.distanceTransform((~ma).astype('uint8'),cv2.DIST_L2,5); db=cv2.distanceTransform((~mb).astype('uint8'),cv2.DIST_L2,5)
        rows.append({'iou':float((ma&mb).sum()/(ma|mb).sum()),'symmetric_distance_px':float((da[mb].mean()+db[ma].mean())/2)})
    if len(rows)!=n: raise ValueError('comparison coverage incomplete')
    return {'frames':len(rows),'foreground_iou':float(np.mean([r['iou'] for r in rows])),'symmetric_distance_px':float(np.mean([r['symmetric_distance_px'] for r in rows])),'worst_frame':int(np.argmax([r['symmetric_distance_px'] for r in rows]))}


def main():
    p=argparse.ArgumentParser();p.add_argument('ir');p.add_argument('--out',required=True);p.add_argument('--theme',default='plot');a=p.parse_args();render(json.loads(Path(a.ir).read_text()),a.out,a.theme)
if __name__=='__main__':main()
