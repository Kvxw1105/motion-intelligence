"""Multi-frame coordinate search for editable upstream Redraw specifications."""
from __future__ import annotations
import copy,json,math,tempfile,os
from pathlib import Path
import cv2,numpy as np
from .metrics import spatial


def optimize(spec,objective,holdout,rounds=2,eligible=None):
    """Calibrate only existing numeric appearance controls. Keep the original if held-out fit regresses."""
    base=copy.deepcopy(spec); best=copy.deepcopy(spec); history=[]; before=float(objective(base)); h0=float(holdout(base)); loss=before
    if not all(math.isfinite(x) for x in (before,h0)): raise ValueError('Nonfinite baseline')
    for n in range(rounds):
        for i,s in enumerate(best.get('scenes',[])):
            if eligible is not None and i not in eligible: continue
            keys=[]
            if s.get('draw')=='points': keys.extend([('count',150,40000),('gain',.5,4)])
            if isinstance(s.get('glow'),dict): keys.append(('glow.strength',.2,3))
            for key,lo,hi in keys:
                def get(obj):
                    e=obj['scenes'][i]; return e['glow'].get('strength',1) if key=='glow.strength' else e.get(key,1)
                def put(obj,v):
                    e=obj['scenes'][i]
                    if key=='glow.strength': e['glow']['strength']=v
                    else: e[key]=int(v) if key=='count' else v
                v=get(best)
                for factor in (1-.25/(n+1),1+.25/(n+1)):
                    trial=copy.deepcopy(best); put(trial,max(lo,min(hi,v*factor))); score=float(objective(trial))
                    if math.isfinite(score) and score<loss-1e-8:
                        best=trial; loss=score; history.append({'round':n,'scene':i,'control':key,'value':get(best),'train_loss':loss})
    h1=float(holdout(best)); accept=math.isfinite(h1) and h1<=h0+1e-8 and loss<before-1e-8
    return (best if accept else base),{'accepted':accept,'train_before':before,'train_after_trial':loss,'holdout_before':h0,'holdout_after_trial':h1,'changes':history}


def calibrate(reference,spec_path,rounds=2,renderer=None):
    if not 1<=rounds<=5: raise ValueError('rounds must be 1..5')
    if renderer is None:
        from rea_video.redraw import Redraw
        renderer=Redraw
    spec_path=Path(spec_path).resolve(); spec=json.loads(spec_path.read_text(encoding='utf-8')); cap=cv2.VideoCapture(str(reference))
    if not cap.isOpened(): raise ValueError('Cannot open reference')
    train=[]; validation=[]; notes=[]; eligible=set()
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        if fps<=0: raise ValueError('Reference FPS unavailable')
        # This calibration uses indexed CFR frames; normalize VFR input before use.
        for scene_i,s in enumerate(spec.get('scenes',[])):
            a,z=float(s['start']),float(s['end']); seen=set(); local=[[],[]]
            for frac,split in [(0.12,0),(0.28,1),(0.45,0),(0.62,1),(0.80,0),(0.92,1)]:
                idx=round((a+(z-a)*frac)*fps); t=idx/fps
                if idx in seen or not a<=t<z: continue
                seen.add(idx); cap.set(cv2.CAP_PROP_POS_FRAMES,idx); ok,img=cap.read()
                if ok:
                    h,w=img.shape[:2]; sz=(min(320,w),max(2,round(min(320,w)*h/w))); local[split].append((t,cv2.resize(img,sz)))
            if min(map(len,local))<2: notes.append({'scene':s.get('id'),'status':'skipped_insufficient_distinct_frames'}); continue
            eligible.add(scene_i); train.extend(local[0]); validation.extend(local[1])
    finally: cap.release()
    if not train or not validation: raise ValueError('No scenes with distinct train/holdout samples')
    fd,tmp=tempfile.mkstemp(suffix='.json',prefix='.rea-cal-',dir=spec_path.parent); os.close(fd); tmp=Path(tmp)
    def loss(candidate,samples):
        tmp.write_text(json.dumps(candidate),encoding='utf-8'); rd=renderer(tmp); vals=[]
        for t,ref in samples:
            got=cv2.resize(rd.frame(t),(ref.shape[1],ref.shape[0]),interpolation=cv2.INTER_AREA); q=spatial(ref,got); vals.append((1-q['ssim'])*.6+q['pixel_mae']*.4)
        return float(np.mean(vals))
    try: final,report=optimize(spec,lambda s:loss(s,train),lambda s:loss(s,validation),rounds,eligible)
    finally: tmp.unlink(missing_ok=True)
    report.update({'train_samples':len(train),'holdout_samples':len(validation),'notes':notes,'limitations':['CFR indexed frame sampling; normalize VFR reference before calibration.','Only existing particle count, gain and glow strength are adjusted; no motion or geometry recovery.']})
    target=spec_path.with_name(spec_path.stem+'.calibrated.json'); log=spec_path.with_name(spec_path.stem+'.calibration.json')
    target.write_text(json.dumps(final,indent=2,ensure_ascii=False),encoding='utf-8'); log.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8'); return report
