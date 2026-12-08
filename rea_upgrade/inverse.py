"""Bounded planar motion inversion. Distinct chromatic rectangles only; abstain on ambiguity."""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
import cv2
import numpy as np
from scipy.optimize import least_squares
from .metrics import frames, probe


def curve(kind, p, t):
    t=np.asarray(t,dtype=float); a=p[0]
    if kind=='constant': return np.full_like(t,a)
    b=p[1]
    if kind=='linear': q=t
    elif kind=='smoothstep': q=t*t*(3-2*t)
    elif kind=='bezier':
        x1,y1,x2,y2=p[2:]; lo=np.zeros_like(t); hi=np.ones_like(t)
        for _ in range(25):
            u=(lo+hi)/2; x=3*(1-u)**2*u*x1+3*(1-u)*u*u*x2+u**3
            lo=np.where(x<t,u,lo); hi=np.where(x>=t,u,hi)
        u=(lo+hi)/2; q=3*(1-u)**2*u*y1+3*(1-u)*u*u*y2+u**3
    elif kind=='spring':
        decay,omega=p[2:]; q=1-np.exp(-decay*t)*(np.cos(omega*t)+decay/omega*np.sin(omega*t))
    else: raise ValueError(kind)
    return a+b*q


def fit_channel(t,y):
    """Deterministic interleaved train/selection/test; test does not choose model."""
    t=np.asarray(t); y=np.asarray(y); n=len(t)
    if n<15: return None
    sel=np.arange(n)%5==1; test=np.arange(n)%5==3; train=~(sel|test)
    span=max(float(np.ptp(y[train])),1.0); a=float(y[train][0]); b=float(y[train][-1]-a)
    candidates=[]
    for kind,starts,bounds in [('constant',[[a]],([-np.inf],[np.inf])),('linear',[[a,b]],([-np.inf]*2,[np.inf]*2)),('smoothstep',[[a,b]],([-np.inf]*2,[np.inf]*2)),('bezier',[[a,b,.25,.1,.75,.9],[a,b,.15,0,.35,1]],([-np.inf,-np.inf,0,-1,0,-1],[np.inf,np.inf,1,2,1,2])),('spring',[[a,b,d,w] for d in (2,6,12) for w in (4,10,18)],([-np.inf,-np.inf,.1,.5],[np.inf,np.inf,30,40]))]:
        residual=lambda p:(curve(kind,p,t[train])-y[train])/span
        best=min((least_squares(residual,p,bounds=bounds,max_nfev=250,loss='soft_l1',f_scale=.03,diff_step=1e-3) for p in starts),key=lambda r:float(np.mean(residual(r.x)**2)))
        rmse=lambda mask:float(np.sqrt(np.mean((curve(kind,best.x,t[mask])-y[mask])**2)))
        val=rmse(sel); candidates.append({'kind':kind,'params':best.x.tolist(),'selection_rmse':val,'test_rmse':rmse(test),'score':val/span+.003*len(best.x)})
    candidates.sort(key=lambda r:r['score']); top=candidates[0].copy(); top['alternatives']=[{k:r[k] for k in ('kind','selection_rmse','score')} for r in candidates]
    top['test_relative_rmse']=top['test_rmse']/span; top['identifiability']='ambiguous' if candidates[1]['score']-top['score']<.012 else 'preferred_candidate_not_source_proof'
    top['counts']={'train':int(train.sum()),'selection':int(sel.sum()),'test':int(test.sum())}; return top


def hue_dist(h,x): return np.abs((h.astype(np.int16)-int(x)+90)%180-90)


def detect(im,hue):
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV); mask=((hue_dist(hsv[:,:,0],hue)<=8)&(hsv[:,:,1]>100)&(hsv[:,:,2]>55)).astype('uint8')*255
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)); cs,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    cs=sorted([c for c in cs if cv2.contourArea(c)>=120],key=cv2.contourArea,reverse=True)
    if not cs: return None,'missing'
    if len(cs)>1 and cv2.contourArea(cs[1])>.25*cv2.contourArea(cs[0]): return None,'ambiguous_multiple_same_hue'
    c=cs[0]; (x,y),(w,h),angle=cv2.minAreaRect(c)
    if min(w,h)<8 or cv2.contourArea(c)/(w*h)<.78: return None,'non_rectangular_or_occluded'
    if w<h: w,h=h,w; angle+=90
    if w/h<1.3: return None,'orientation_ambiguous'
    inner=np.zeros(mask.shape,np.uint8); cv2.drawContours(inner,[c],0,255,-1); inner=cv2.erode(inner,np.ones((5,5),np.uint8)); pix=im[inner>0]
    if not len(pix): return None,'too_small'
    return [float(x),float(y),float(w),float(h),float(angle)],np.median(pix,axis=0)[::-1].astype(int).tolist()


def runs(flags):
    out=[]; start=None
    for i,v in enumerate([*flags,False]):
        if v and start is None:start=i
        elif not v and start is not None:out.append([start,i]);start=None
    return out


def invert(path,hz=24,max_seconds=12):
    if not 5<=hz<=30 or not 0<max_seconds<=20: raise ValueError('bounded hz/duration required')
    meta=probe(path); w,h=meta['width'],meta['height']; duration=meta['duration']
    if duration>max_seconds or w*h>640*480: raise ValueError('duration/resolution exceeds bounded planar profile')
    n=math.ceil(duration*hz); images=list(frames(path,w,h,hz,n,normalize_video=True)); n=len(images)
    if n<20 or n/hz<duration-2/hz: raise ValueError('insufficient decoded coverage')
    # Dominant hue discovery over actual video, no fixture metadata.
    hist=np.zeros(180,dtype=np.int64)
    for im in images:
        hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV); hist+=np.bincount(hsv[:,:,0][(hsv[:,:,1]>100)&(hsv[:,:,2]>55)],minlength=180)
    hues=[]; smooth=sum(np.roll(hist,k) for k in range(-3,4))
    for _ in range(6):
        j=int(np.argmax(smooth));
        if smooth[j]<max(120*n*.25,hist.sum()*.07):break
        hues.append(j);smooth[hue_dist(np.arange(180),j)<=18]=0
    objects=[]; rejected=[]
    for hue in sorted(hues):
        obs=[]; colors=[]; missing=[]
        for i,im in enumerate(images):
            v,c=detect(im,hue)
            if v is None:missing.append({'frame':i,'reason':c});continue
            obs.append([i,*v]);colors.append(c)
        if len(obs)<max(15,n*.5):rejected.append({'hue':hue,'reason':'insufficient_unambiguous_observations','count':len(obs)});continue
        arr=np.array(obs); arr[:,5]=np.rad2deg(np.unwrap(np.deg2rad(arr[:,5]*2)))/2
        t=arr[:,0]/max(1,n-1); chans={k:fit_channel(t,arr[:,i+1]) for i,k in enumerate(('x','y','width','height','angle'))}
        if any(v is None for v in chans.values()):continue
        # Ambiguous duplicate/partial shape is not inferred to be a disappearance.
        untrusted=any(x['reason']!='missing' for x in missing)
        model_error=any(v['test_relative_rmse']>.12 and v['test_rmse']>2 for v in chans.values())
        bad_geometry=any(np.min(curve(chans[k]['kind'],chans[k]['params'],np.linspace(0,1,n)))<=0 for k in ('width','height'))
        flags=np.zeros(n,bool);flags[arr[:,0].astype(int)]=True
        objects.append({'id':f'hue-{hue:03d}','shape_hypothesis':'rectangle','evidence':{'observed_fraction':len(obs)/n,'max_test_relative_rmse':max(v['test_relative_rmse'] for v in chans.values()),'meaning':'coverage and interpolation residual, not a calibrated probability'},'rgb':np.median(colors,axis=0).astype(int).tolist(),'observations':arr.tolist(),'missing':missing,'visible_frame_runs':runs(flags),'channels':chans,'status':'review_required' if untrusted or model_error or bad_geometry else 'candidate','visibility_note':'Missing means unobserved; occlusion, removal or detection failure are not distinguished. Angle modulo 180 degrees.'})
    corners=np.array([im[[0,0,-1,-1],[0,-1,0,-1],::-1] for im in images]); bg=np.median(corners.reshape(-1,3),axis=0).astype(int)
    return {'schema':'mie.motion-ir/0.3','source_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'size':[w,h],'fps':hz,'duration':n/hz,'frame_count':n,'clock':{'basis':'normalized video presentation grid','unit':'seconds','sample_hz':hz,'fit_time':'frame_index / (frame_count - 1)'},'background_rgb':bg.tolist(),'objects':objects,'rejected':rejected,'status':'review_required' if rejected or not objects or any(o['status']!='candidate' for o in objects) else 'candidate','limits':['Planar constant-background, distinct saturated non-square rectangles; not general tracking.','Tracks are color identities, not semantic IDs; same-hue collisions abstain.','Parametric curve families are hypotheses; spring frequency and decay in normalized clip time, not unique physical constants.','No layer depth or occluder geometry inferred; missing runs are observed visibility proxy.','Interleaved holdout measures interpolation, not unseen-video generalization.']}


def export(ir,out):
    """Editable JSON + absolute-time Canvas source. No reference media embedded."""
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    (out/'motion-ir.json').write_text(json.dumps(ir,indent=2,allow_nan=False))
    if ir['status']!='candidate':return False
    spec={k:ir[k] for k in ('size','fps','duration','frame_count','background_rgb')};spec['objects']=[{k:o[k] for k in ('id','rgb','visible_frame_runs','channels')} for o in ir['objects']]
    for o in spec['objects']:o['channels']={k:{kk:v[kk] for kk in ('kind','params')} for k,v in o['channels'].items()}
    (out/'animation.json').write_text(json.dumps(spec,indent=2)); (out/'animation.html').write_text(HTML.replace('__SPEC__',json.dumps(spec)))
    return True


HTML='''<!doctype html><meta charset="utf-8"><title>Motion IR editable render</title><style>body{margin:0;background:#171717;color:white;font:14px system-ui}canvas{display:block}button,input{margin:8px}</style><canvas id="stage"></canvas><button id="play">Play / pause</button><input id="seek" type="range" min="0" step="0.001"><script>
const spec=__SPEC__; const c=document.querySelector('canvas'),ctx=c.getContext('2d');[c.width,c.height]=spec.size; const rgb=v=>`rgb(${v.join(',')})`;
function curve({kind,params:p},t){let [a,b,x1,y1,x2,y2]=p,q=t;if(kind==='constant')return a;if(kind==='smoothstep')q=t*t*(3-2*t);if(kind==='bezier'){let lo=0,hi=1;for(let i=0;i<25;i++){let u=(lo+hi)/2,x=3*(1-u)**2*u*x1+3*(1-u)*u*u*x2+u**3;if(x<t)lo=u;else hi=u;}let u=(lo+hi)/2;q=3*(1-u)**2*u*y1+3*(1-u)*u*u*y2+u**3;}if(kind==='spring')q=1-Math.exp(-x1*t)*(Math.cos(y1*t)+x1/y1*Math.sin(y1*t));return a+b*q;}
window.renderAt=function(seconds){const frame=Math.max(0,Math.min(spec.frame_count-1,seconds*spec.fps)),t=frame/Math.max(1,spec.frame_count-1);ctx.fillStyle=rgb(spec.background_rgb);ctx.fillRect(0,0,c.width,c.height);for(const o of spec.objects){if(!o.visible_frame_runs.some(([a,b])=>frame>=a&&frame<b))continue;let v=k=>curve(o.channels[k],t);ctx.save();ctx.translate(v('x'),v('y'));ctx.rotate(v('angle')*Math.PI/180);ctx.fillStyle=rgb(o.rgb);let w=v('width'),h=v('height');ctx.fillRect(-w/2,-h/2,w,h);ctx.restore();}seek.value=seconds;};
let playing=false,start=0,pos=0;seek.max=(spec.frame_count-1)/spec.fps;seek.oninput=()=>{playing=false;pos=+seek.value;renderAt(pos)};play.onclick=()=>{playing=!playing;start=performance.now()-pos*1000};function tick(now){if(playing){pos=((now-start)/1000)%spec.duration;renderAt(pos)}requestAnimationFrame(tick)}renderAt(0);requestAnimationFrame(tick);
</script>'''


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--out',required=True);p.add_argument('--hz',type=int,default=24);p.add_argument('--with-evidence',action='store_true');a=p.parse_args();ir=invert(a.video,a.hz);ok=export(ir,a.out);
    if a.with_evidence:
        from .evidence import build
        out=Path(a.out);build(a.video,out/'evidence',min(a.hz,24),12,min(ir['size'][0],480)); ep=out/'evidence/motion-ir.json';ir['evidence_link']={'path':'evidence/motion-ir.json','sha256':hashlib.sha256(ep.read_bytes()).hexdigest(),'source_sha256':ir['source_sha256'],'note':'same source, independent evidence grid; join by seconds'};(out/'motion-ir.json').write_text(json.dumps(ir,indent=2,allow_nan=False))
    print(json.dumps({'status':ir['status'],'objects':len(ir['objects']),'exported':ok}));raise SystemExit(0 if ok else 2)
