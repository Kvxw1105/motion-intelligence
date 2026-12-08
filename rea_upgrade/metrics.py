"""PTS-resampled comparison and temporal diagnostics. No external model calls."""
from __future__ import annotations
import json, math, subprocess, tempfile, itertools
from pathlib import Path
import cv2
import numpy as np


def probe(path):
    p = subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_streams','-show_format','-of','json',str(path)],capture_output=True,text=True,check=True)
    j=json.loads(p.stdout); s=j['streams'][0]
    duration=float(s.get('duration') or j['format'].get('duration') or 0)
    if not math.isfinite(duration) or duration<=0: raise ValueError('No reliable positive duration')
    rot=next((int(x.get('rotation',0)) for x in s.get('side_data_list',[]) if 'rotation' in x),0)
    w,h=int(s['width']),int(s['height'])
    if rot%180: w,h=h,w
    return {'duration':duration,'width':w,'height':h,'rotation':rot}


def frames(path,width,height,hz,limit,normalize_video=False):
    # fps filter samples decoded presentation time, rather than assuming frame index / average FPS.
    with tempfile.TemporaryFile() as err:
        cmd=['ffmpeg','-nostdin','-v','error','-threads','1','-i',str(path),'-an','-sn','-vf',('setpts=PTS-STARTPTS,' if normalize_video else '')+f'fps={hz}:start_time=0,scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2','-frames:v',str(limit),'-pix_fmt','bgr24','-threads','1','-f','rawvideo','pipe:1']
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err)
        try:
            for _ in range(limit):
                b=p.stdout.read(width*height*3)
                if not b: break
                if len(b)!=width*height*3: raise RuntimeError('Truncated decoded frame')
                yield np.frombuffer(b,np.uint8).reshape(height,width,3).copy()
            if p.wait(timeout=15):
                err.seek(0); raise RuntimeError(err.read().decode(errors='replace')[-2000:])
        finally:
            if p.poll() is None: p.kill(); p.wait()
            p.stdout.close()


def gray(a): return cv2.cvtColor(a,cv2.COLOR_BGR2GRAY).astype(np.float32)/255


def spatial(a,b):
    x,y=gray(a),gray(b)
    blur=lambda z: cv2.GaussianBlur(z,(7,7),1.5)
    mx,my=blur(x),blur(y); vx=np.maximum(0,blur(x*x)-mx*mx); vy=np.maximum(0,blur(y*y)-my*my); cov=blur(x*y)-mx*my
    ssim=((2*mx*my+0.01**2)*(2*cov+0.03**2))/((mx*mx+my*my+0.01**2)*(vx+vy+0.03**2))
    ex=cv2.Canny((x*255).astype('uint8'),50,150)>0; ey=cv2.Canny((y*255).astype('uint8'),50,150)>0
    # One pixel tolerance for encoded edge jitter, symmetric precision / recall.
    k=np.ones((3,3),np.uint8); dx=cv2.dilate(ex.astype('uint8'),k)>0; dy=cv2.dilate(ey.astype('uint8'),k)>0
    p=float((ey&dx).sum()/max(1,ey.sum())); r=float((ex&dy).sum()/max(1,ex.sum()))
    edge=1.0 if not ex.any() and not ey.any() else 2*p*r/max(1e-12,p+r)
    lab_a=cv2.cvtColor(a,cv2.COLOR_BGR2LAB).astype(np.float32); lab_b=cv2.cvtColor(b,cv2.COLOR_BGR2LAB).astype(np.float32)
    return {'ssim':float(np.clip(ssim.mean(),-1,1)),'edge_f1':edge,'lab_mae':float(np.abs(lab_a-lab_b).mean()/255),'pixel_mae':float(np.abs(a.astype('float32')-b.astype('float32')).mean()/255)}


def temporal(prev_a,a,prev_b,b,hz):
    x,y,xx,yy=[gray(z) for z in (prev_a,a,prev_b,b)]
    da=y-x; db=yy-xx
    # Motion residual compares signed changes, including direction and onset.
    residual=float(np.abs(da-db).mean())
    flow=lambda u,v: cv2.calcOpticalFlowFarneback((u*255).astype('uint8'),(v*255).astype('uint8'),None,0.5,3,15,3,5,1.2,0)
    fa,fb=flow(x,y),flow(xx,yy)
    ma=np.linalg.norm(fa,axis=2); mb=np.linalg.norm(fb,axis=2); mask=(ma>0.4)|(mb>0.4)
    e=np.linalg.norm(fa-fb,axis=2)
    return {'change_mae':residual,'motion_energy_ref':float(np.abs(da).mean()),'motion_energy_candidate':float(np.abs(db).mean()),'flow_error_px_per_s':float(e[mask].mean()*hz) if mask.any() else 0.0,'active_motion_fraction':float(mask.mean())}


def compare(reference,candidate,out,hz=5,width=320,max_seconds=120):
    if not 1<=hz<=15 or not 64<=width<=960 or not 0<max_seconds<=600: raise ValueError('Invalid sampling limits')
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    r,c=probe(reference),probe(candidate)
    aspect=r['width']/r['height']; other=c['width']/c['height']; height=max(2,round(width/aspect/2)*2)
    if height>960: raise ValueError('Reference aspect too narrow for requested width')
    duration=min(r['duration'],c['duration'],max_seconds); limit=max(1,math.ceil(duration*hz)); rows=[]; worst=[]; prev=None
    ga=frames(reference,width,height,hz,limit); gb=frames(candidate,width,height,hz,limit)
    try:
        for i,(a,b) in enumerate(zip(ga,gb)):
            q=spatial(a,b)
            if prev is not None: q.update(temporal(prev[0],a,prev[1],b,hz))
            q['t']=i/hz; rows.append(q); prev=(a,b)
            # Do not conceal failure by averaging everything into one arbitrary score.
            rank=(1-q['ssim'])+q['pixel_mae']+q.get('change_mae',0)
            worst.append((rank,i,a,b)); worst=sorted(worst,key=lambda z:z[0],reverse=True)[:6]
    finally: ga.close(); gb.close()
    if not rows: raise ValueError('No overlapping decoded samples')
    means={k:float(np.mean([x[k] for x in rows if k in x])) for k in rows[-1] if k!='t'}
    expected=limit; duration_mismatch=abs(r['duration']-c['duration'])>max(0.2,1/hz); aspect_mismatch=abs(aspect/other-1)>0.02
    report={'schema':'rea-upgrade.compare/0.1','reference':r,'candidate':c,'sample_hz':hz,'sample_size':[width,height],'samples':len(rows),'expected_samples':expected,'compared_seconds':len(rows)/hz,'coverage_ref':min(1,len(rows)/hz/r['duration']),'coverage_candidate':min(1,len(rows)/hz/c['duration']),'duration_mismatch':duration_mismatch,'aspect_mismatch':aspect_mismatch,'sample_limit_reached':min(r['duration'],c['duration'])>max_seconds,'decode_shortfall':len(rows)<expected-1,'means':means,'worst_times':[i/hz for _,i,_,_ in worst],'frames':rows,'limitations':['Metrics are decoded appearance and motion proxies, not semantic identity or original source recovery.','Motion flow on cuts, occlusion, textureless regions can be unreliable.','Audio is not compared.']}
    report['coverage_gate']=not(duration_mismatch or aspect_mismatch or report['sample_limit_reached'] or report['decode_shortfall'])
    panels=[]
    for _,i,a,b in worst:
        d=cv2.absdiff(a,b); d=np.minimum(d.astype('uint16')*3,255).astype('uint8'); panel=np.hstack([a,b,d]); panel=cv2.copyMakeBorder(panel,24,0,0,0,cv2.BORDER_CONSTANT,value=(25,25,25)); cv2.putText(panel,f'{i/hz:.2f}s | reference / candidate / amplified difference',(6,17),cv2.FONT_HERSHEY_SIMPLEX,.42,(255,255,255),1,cv2.LINE_AA); panels.append(panel)
    cv2.imwrite(str(out/'worst-frames.jpg'),np.vstack(panels)); (out/'comparison.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8'); return report
