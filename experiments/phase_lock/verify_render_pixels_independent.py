"""Independent encoded-media acceptance, not the creator's score clock."""
from pathlib import Path
import json,sys,hashlib
import cv2 as cv
import numpy as np
from scipy.signal import find_peaks

def one_largest(mask):
    _, _, stats, centers = cv.connectedComponentsWithStats(mask.astype('uint8'), 8)
    if len(stats)<=1:return [float('nan'),float('nan')]
    j=int(np.argmax(stats[1:,cv.CC_STAT_AREA])+1)
    if stats[j,cv.CC_STAT_AREA]<4:return [float('nan'),float('nan')]
    return centers[j]

def inspect(path):
    cap=cv.VideoCapture(str(path))
    fps=cap.get(cv.CAP_PROP_FPS)
    wh=(int(cap.get(3)),int(cap.get(4)))
    M,C=[],[]
    # downscale deterministically. Center and masks based on the visible artwork only.
    Wx,Hx=480,640
    yy,xx=np.mgrid[:Hx,:Wx]
    d=np.hypot(xx-240,yy-432.5)
    band=(d>37)&(d<136)
    upper=(xx>80)&(xx<400)&(yy>52)&(yy<323)
    while True:
        ok,raw=cap.read()
        if not ok:break
        f=cv.resize(raw,(Wx,Hx),interpolation=cv.INTER_AREA)
        hsv=cv.cvtColor(f,cv.COLOR_BGR2HSV)
        h,s,v=cv.split(hsv)
        ruby=band & (((h<=9)|(h>=162)) & (s>155) & (v>130))
        cyan=upper & ((h>=77)&(h<=112)&(s>62)&(v>161))
        M.append(one_largest(ruby)); C.append(one_largest(cyan))
    def fill(x):
        t=np.arange(len(x));valid=np.isfinite(x)
        if np.count_nonzero(valid)<max(5,len(x)*.65):
            raise ValueError(f"insufficient observed pixels {np.count_nonzero(valid)}/{len(x)}")
        return np.interp(t,t[valid],x[valid])
    M=np.asarray(M); C=np.asarray(C); n=len(M)
    th=np.rad2deg(np.unwrap(np.arctan2(fill(M[:,1])-432.5,fill(M[:,0])-240)))
    y=fill(C[:,1])
    driver=find_peaks(y,prominence=32,distance=49)[0]
    turn=[]
    for centre in driver:
        low=max(0,int(centre)-40); high=min(n-1,int(centre)+40)
        before=float(np.median(th[low:low+4]))
        after=float(np.median(th[high-4:high]))
        if after-before<55 or after-before>130:
            raise ValueError(f"no observed forward indexed step around frame {centre}: {after-before}")
        j=int(low+np.argmin(np.abs(th[low:high]-(before+after)*.5)))
        turn.append({'driver_peak_frame':int(centre),'wheel_step_mid_frame':j,'delay_frames':j-int(centre),'approx_index_degrees':round(after-before,3)})
    if len(turn)<3: raise ValueError('not enough complete cycles')
    return {'name':Path(path).name,'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'fps':fps,'resolution':wh,'frames':n,'ruby_detected':int(np.isfinite(M[:,0]).sum()),'cyan_detected':int(np.isfinite(C[:,0]).sum()),'cycles':turn,'median_delay_frames':float(np.median([r['delay_frames'] for r in turn]))}

if __name__=='__main__':
    cv.setNumThreads(2)
    result=[inspect(Path(p)) for p in sys.argv[2:]]
    out=Path(sys.argv[1]);out.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
