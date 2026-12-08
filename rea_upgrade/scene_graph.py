"""Bounded planar scene graph: observations, association hypotheses, vector keyframes.
Uses OpenCV geometry and SciPy global assignment, no learned weights or source footage.
"""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
from .metrics import probe, frames
from .inverse import runs


def detect(im, bg):
    mask=(np.max(np.abs(im.astype(np.int16)-bg),axis=2)>42).astype(np.uint8)*255
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    out=[]
    for c in contours:
        area=cv2.contourArea(c)
        if area<100: continue
        (x,y),(w,h),ang=cv2.minAreaRect(c)
        if min(w,h)<5: continue
        if w<h: w,h=h,w;ang+=90
        fill=area/(w*h); perimeter=cv2.arcLength(c,True)
        circ=4*np.pi*area/max(1,perimeter**2)
        shape='circle' if w/h<1.2 and .65<fill<.88 and circ>.75 else 'rectangle' if fill>.88 else 'unknown'
        inner=np.zeros(mask.shape,np.uint8);cv2.drawContours(inner,[c],0,255,-1)
        inner=cv2.erode(inner,np.ones((5,5),np.uint8)); pix=im[inner>0]
        if len(pix)<10: continue
        rgb=np.median(pix,axis=0)[::-1].astype(int)
        # Mixed contours cannot be treated as one colored object.
        spread=float(np.percentile(np.linalg.norm(pix[:,::-1].astype(float)-rgb,axis=1),90))
        if spread>65: shape='unknown'
        if shape=='circle':
            (x,y),r=cv2.minEnclosingCircle(c);w=h=2*r;ang=0.
        out.append(dict(x=float(x),y=float(y),w=float(w),h=float(h),angle=float(ang%180),shape=shape,rgb=rgb.tolist(),area=float(area),bbox=list(cv2.boundingRect(c)),fill=float(fill),color_spread=spread))
    return sorted(out,key=lambda d:(d['x'],d['y']))


def predicted(track,i):
    obs=track['obs'];a=obs[-1]; p=np.array([a['x'],a['y']]);
    if len(obs)>1:
        b=obs[-2];dt=a['frame']-b['frame'];v=(p-[b['x'],b['y']])/max(dt,1);p=p+v*(i-a['frame'])
    return p


def cost(track,d,i):
    a=track['obs'][-1]; gap=i-a['frame']; dist=np.linalg.norm(predicted(track,i)-[d['x'],d['y']]); color=np.linalg.norm(np.array(a['rgb'])-d['rgb'])
    scale=abs(math.log(max(d['area'],1)/max(a['area'],1)))
    if dist>15+7*gap or color>70 or scale>.8:return 1e4
    return float(dist/(12+3*gap)+color/65+scale*1.4+(0.6 if a['shape']!=d['shape'] else 0))


def track_frames(detections,max_gap=8):
    tracks=[]; events=[]; blocked=set()
    for i,ds in enumerate(detections):
        live=[t for t in tracks if i-t['obs'][-1]['frame']<=max_gap+1]
        # A contour spanning two predicted centers is an unresolved merge, not an identity.
        skip=set(); blocked=set()
        for j,d in enumerate(ds):
            x,y,w,h=d['bbox']; inside=[t for t in live if x-4<=predicted(t,i)[0]<=x+w+4 and y-4<=predicted(t,i)[1]<=y+h+4 and (d['shape']=='unknown' or np.linalg.norm(np.array(t['obs'][-1]['rgb'])-d['rgb'])<70)]
            if len(inside)>1:
                ids=[t['id'] for t in inside];events.append(dict(frame=i,kind='unresolved_merge',tracks=ids,detection=j));skip.add(j);blocked.update(ids)
            elif d['shape']=='unknown':
                events.append(dict(frame=i,kind='unresolved_geometry',detection=j));skip.add(j)
        live=[t for t in live if t['id'] not in blocked]; js=[j for j in range(len(ds)) if j not in skip]; used=set()
        if live and js:
            mat=np.array([[cost(t,ds[j],i) for j in js] for t in live]); rr,cc=linear_sum_assignment(mat)
            for a,b in zip(rr,cc):
                if mat[a,b]>2.5:continue
                t=live[a];j=js[b];other=np.delete(mat[:,b],a);row=np.delete(mat[a],b)
                margin=min(float(other.min()) if len(other) else 1e4,float(row.min()) if len(row) else 1e4)-mat[a,b]
                if margin<.22:
                    events.append(dict(frame=i,kind='ambiguous_association',tracks=[t['id']],detection=j,margin=float(margin)));skip.add(j);continue
                t['obs'].append(dict(ds[j],frame=i,association_cost=float(mat[a,b]),margin=float(min(margin,100))));used.add(j)
        for j,d in enumerate(ds):
            if j not in used and j not in skip:
                tracks.append(dict(id=f'obj-{len(tracks)+1:03d}',obs=[dict(d,frame=i,association_cost=None,margin=None)]))
    return tracks,events


def simplify(x,y,tol):
    """Vector-valued piecewise-linear keyframes; choose knots only on training samples."""
    if len(x)<3:return list(range(len(x)))
    q=(x-x[0])/max(1,x[-1]-x[0]);line=y[0]+q[:,None]*(y[-1]-y[0]);err=np.max(np.abs(y-line),axis=1);k=int(np.argmax(err))
    if err[k]<=tol or k in (0,len(x)-1):return [0,len(x)-1]
    return simplify(x[:k+1],y[:k+1],tol)[:-1]+[k+i for i in simplify(x[k:],y[k:],tol)]


def compile_track(t,n):
    obs=t['obs']; by={o['frame']:o for o in obs}; flags=[i in by for i in range(n)];segments=[]; errors=[]
    for a,b in runs(flags):
        part=[by[i] for i in range(a,b)]; x=np.array([o['frame'] for o in part]); y=np.array([[o[k] for k in ('x','y','w','h','angle')] for o in part]);y[:,4]=np.rad2deg(np.unwrap(np.deg2rad(y[:,4]*2)))/2
        if all(o['shape']=='circle' for o in part):y[:,4]=0
        shape=part[0]['shape'];hold=(np.arange(len(x))%5==2)&(x!=x[0])&(x!=x[-1]); train=~hold
        idx=np.flatnonzero(train)[simplify(x[train],y[train],1.0)]
        # Piecewise geometry is valid only for observed runs, not across an occlusion.
        if hold.any():
            pred=np.stack([np.interp(x[hold],x[idx],y[idx,k]) for k in range(5)],axis=1);errors.extend(np.abs(pred-y[hold]).tolist())
        segments.append(dict(start=a,end=b,shape=shape,shape_consistent=all(o['shape']==shape for o in part),keyframes=[[int(x[k]),*y[k].tolist()] for k in idx],rgb=np.median([o['rgb'] for o in part],axis=0).astype(int).tolist()))
    return dict(id=t['id'],observations=obs,segments=segments,holdout_samples=len(errors),holdout_mae=np.mean(errors,axis=0).tolist() if errors else None,visibility='observed_only')


def relations(tracks,hz):
    edges=[]
    for t in tracks:
        a=t['observations']
        for u in tracks:
            if t is u:continue
            b=u['observations'];gap=b[0]['frame']-a[-1]['frame'];dist=float(np.linalg.norm(np.array([a[-1]['x'],a[-1]['y']])-[b[0]['x'],b[0]['y']]))
            if 1<=gap<=max(2,round(.25*hz)) and dist<=24:
                edges.append(dict(kind='visual_handoff_candidate',source=t['id'],target=u['id'],frame=b[0]['frame'],gap_frames=gap,distance_px=dist,evidence=[a[-1]['frame'],b[0]['frame']],status='hypothesis_not_causality'))
    for e in edges:
        if sum(z['source']==e['source'] or z['target']==e['target'] for z in edges)>1:e['status']='ambiguous_multiple_candidates'
    for k,t in enumerate(tracks):
        for u in tracks[k+1:]:
            a={o['frame']:o for o in t['observations']}; b={o['frame']:o for o in u['observations']}
            common=sorted(a.keys()&b.keys());previous=None
            for f in common:
                dx=a[f]['x']-b[f]['x']
                if abs(dx)<3:continue
                sign=1 if dx>0 else -1
                if previous and sign!=previous[1] and f-previous[0]<=max(3,round(.3*hz)):
                    edges.append(dict(kind='horizontal_order_swap',source=t['id'],target=u['id'],frame=f,evidence=[previous[0],f],status='observed_order_change_not_collision'))
                previous=(f,sign)
        for a,b in zip(t['segments'],t['segments'][1:]):
            edges.append(dict(kind='observation_gap',source=t['id'],target=t['id'],frame=b['start'],evidence=[a['end']-1,b['start']],gap_frames=b['start']-a['end'],status='identity_hypothesis_across_unobserved_interval'))
            if a['shape']!=b['shape']:
                edges.append(dict(kind='shape_change_candidate',source=t['id'],target=t['id'],frame=b['start'],evidence=[a['end']-1,b['start']],status='hypothesis_not_morph_proof'))
    return edges


def analyze(path,hz=24):
    meta=probe(path);w,h=meta['width'],meta['height'];duration=meta['duration']
    if not 5<=hz<=30 or duration>20 or w*h>640*480:raise ValueError('bounded planar profile')
    ims=list(frames(path,w,h,hz,math.ceil(duration*hz),normalize_video=True));n=len(ims)
    if n<8 or n/hz<duration-2/hz:raise ValueError('insufficient coverage')
    bg=np.median(np.array([im[[0,0,-1,-1],[0,-1,0,-1]] for im in ims]).reshape(-1,3),axis=0).astype(int)
    ds=[detect(im,bg) for im in ims];raw,events=track_frames(ds,max_gap=round(hz*.4));ts=[compile_track(t,n) for t in raw if len(t['obs'])>=3]
    rejected=[t['id'] for t in raw if len(t['obs'])<3];edges=relations(ts,hz)
    for t in ts:
        for a,b in zip(t['observations'],t['observations'][1:]):
            if a['shape']!=b['shape']:edges.append(dict(kind='shape_change_candidate',source=t['id'],target=t['id'],frame=b['frame'],evidence=[a['frame'],b['frame']],status='hypothesis_not_morph_proof'))
    return dict(schema='mie.motion-ir/0.4',source_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),size=[w,h],fps=hz,frame_count=n,duration=n/hz,background_rgb=bg[::-1].tolist(),objects=ts,events=events,relations=edges,rejected_short_tracks=rejected,status='review_required' if events or rejected or not ts or any(not s['shape_consistent'] for t in ts for s in t['segments']) or any(e['kind']=='shape_change_candidate' or e['status']=='ambiguous_multiple_candidates' for e in edges) else 'candidate',limits=['Flat background, separated solid geometric shapes; not general object detection.','Association costs/margins are not calibrated probabilities. Missing observations are not proof of occlusion.','Unresolved merges/geometry block automatic export. Relations are temporal/proximity hypotheses, not causal claims.','No depth or camera recovery; piecewise linear model approximates motion, not original easing.'])


def export(ir,out,source=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    if source is not None:
        from .evidence import build
        if hashlib.sha256(Path(source).read_bytes()).hexdigest()!=ir['source_sha256']:raise ValueError('evidence source mismatch')
        build(source,out/'evidence',min(ir['fps'],24),12,min(ir['size'][0],480))
        ep=out/'evidence/motion-ir.json';ir['evidence_link']={'path':'evidence/motion-ir.json','sha256':hashlib.sha256(ep.read_bytes()).hexdigest(),'source_sha256':ir['source_sha256'],'join':'normalized presentation seconds'}
    (out/'motion-ir.json').write_text(json.dumps(ir,indent=2,allow_nan=False))
    if ir['status']!='candidate':return False
    spec={k:ir[k] for k in ('size','fps','frame_count','duration','background_rgb','relations')};spec['objects']=[{k:t[k] for k in ('id','segments')} for t in ir['objects']]
    (out/'scene.json').write_text(json.dumps(spec,indent=2));return True


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--out',required=True);p.add_argument('--hz',type=int,default=24);p.add_argument('--with-evidence',action='store_true');a=p.parse_args();ir=analyze(a.video,a.hz);ok=export(ir,a.out,a.video if a.with_evidence else None);print(json.dumps({'status':ir['status'],'objects':len(ir['objects']),'events':len(ir['events']),'relations':ir['relations'],'exported':ok}));raise SystemExit(0 if ok else 2)
