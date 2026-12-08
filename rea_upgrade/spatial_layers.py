"""Bounded 2-D registration and editable layered reconstruction; no hidden-depth claims."""
import argparse, hashlib, json, math
from pathlib import Path
import cv2
import numpy as np
from .metrics import probe, frames
from .scene_graph import simplify


def chroma(im):
    return cv2.cvtColor(im, cv2.COLOR_BGR2HSV)


def camera(reference, image, prior=None):
    """Reference-to-current similarity from neutral features; abstain on weak support."""
    a,b=[cv2.cvtColor(x,cv2.COLOR_BGR2GRAY) for x in (reference,image)]
    mask=(chroma(reference)[:,:,1]<35).astype(np.uint8)*255
    mask=cv2.erode(mask,np.ones((13,13),np.uint8))
    p=cv2.goodFeaturesToTrack(a,250,.015,5,mask=mask)
    if p is None or len(p)<12:return {'status':'unknown','reason':'insufficient_texture'}
    guess=None if prior is None else cv2.transform(p,np.asarray(prior,dtype=np.float32))
    q,s,_=cv2.calcOpticalFlowPyrLK(a,b,p,guess,winSize=(25,25),maxLevel=1,flags=0 if guess is None else cv2.OPTFLOW_USE_INITIAL_FLOW)
    if q is None:return {'status':'unknown','reason':'flow_failed'}
    r,s2,_=cv2.calcOpticalFlowPyrLK(b,a,q,p.copy(),winSize=(25,25),maxLevel=1,flags=cv2.OPTFLOW_USE_INITIAL_FLOW)
    if r is None:return {'status':'unknown','reason':'backward_flow_failed'}
    q=q.reshape(-1,2);p=p.reshape(-1,2);r=r.reshape(-1,2)
    ok=(s.ravel()>0)&(s2.ravel()>0)&(np.linalg.norm(r-p,axis=1)<.9)&np.isfinite(q).all(axis=1)
    p,q=p[ok],q[ok]
    if len(p)<12:return {'status':'unknown','reason':'insufficient_consistent_tracks'}
    M,inl=cv2.estimateAffinePartial2D(p,q,method=cv2.RANSAC,ransacReprojThreshold=1.4,maxIters=2000,confidence=.99)
    if M is None:return {'status':'unknown','reason':'registration_failed'}
    yes=inl.ravel().astype(bool); n=int(yes.sum()); ratio=n/len(p)
    coverage=float(cv2.contourArea(cv2.convexHull(p[yes]))/(a.shape[0]*a.shape[1])) if n>=3 else 0
    err=float(np.median(np.linalg.norm(p[yes]@M[:,:2].T+M[:,2]-q[yes],axis=1))) if n else 999.
    scale=float(np.linalg.norm(M[:,0])); angle=float(np.degrees(np.arctan2(M[1,0],M[0,0])))
    if n<12 or ratio<.60 or coverage<.18 or err>.9 or not .8<=scale<=1.25 or abs(angle)>20:
        return dict(status='unknown',reason='weak_or_incompatible_support',inliers=n,ratio=ratio,coverage=coverage,error_px=err)
    return dict(status='measured_similarity_candidate',matrix=M.tolist(),inliers=n,ratio=ratio,coverage=coverage,error_px=err,scale=scale,angle_deg=angle)


def masks(im,hues):
    hsv=chroma(im);h=hsv[:,:,0].astype(int);s=hsv[:,:,1];v=hsv[:,:,2]
    return [((np.minimum(abs(h-c),180-abs(h-c))<=9)&(s>95)&(v>65)).astype(np.uint8) for c in hues]


def find_hues(im):
    hsv=chroma(im); hist=np.bincount(hsv[:,:,0][(hsv[:,:,1]>110)&(hsv[:,:,2]>65)],minlength=180);out=[]
    for _ in range(4):
        k=int(hist.argmax())
        if hist[k]<100:break
        out.append(k);ids=np.arange(180);hist[np.minimum(abs(ids-k),180-abs(ids-k))<=18]=0
    return out


def disk(mask,im):
    c,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    c=[x for x in c if cv2.contourArea(x)>60]
    if len(c)!=1:return None
    c=c[0];(x,y),r=cv2.minEnclosingCircle(c);area=cv2.contourArea(c)
    if r<4:return None
    inner=cv2.erode(mask,np.ones((5,5),np.uint8))>0
    if inner.sum()<10:return None
    return dict(x=float(x),y=float(y),r=float(r),fill=float(area/(np.pi*r*r)),rgb=np.median(im[inner],axis=0)[::-1].astype(int).tolist())


def knots(values,tol=.7):
    x=np.arange(len(values)); y=np.asarray(values); idx=simplify(x,y,tol)
    return [[int(i),*map(float,y[i])] for i in idx]


def evaluate(keys,i):
    a=np.asarray(keys,float);return np.array([np.interp(i,a[:,0],a[:,j]) for j in range(1,a.shape[1])])


def background_primitives(ims,regs):
    """Reconstruct neutral flat fill and bright circular marks as geometry, not a raster plate."""
    h,w=ims[0].shape[:2]; marks=[]; levels=[]
    for im,reg in zip(ims,regs):
        hsv=chroma(im);gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
        neutral=hsv[:,:,1]<35;levels.append(float(np.median(gray[neutral])))
        m=((gray>levels[-1]+38)&neutral).astype(np.uint8)
        c,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        inv=cv2.invertAffineTransform(np.array(reg['matrix']))
        for contour in c:
            (x,y),r=cv2.minEnclosingCircle(contour);area=cv2.contourArea(contour)
            if not 2<=r<=12 or area/(np.pi*r*r)<.55 or min(x,y,w-x,h-y)<r+3:continue
            p=inv[:,:2]@np.array([x,y])+inv[:,2]; radius=r/reg['scale']; color=float(np.median(gray[(cv2.circle(np.zeros((h,w),np.uint8),(round(x),round(y)),max(1,round(r*.5)),1,-1)>0)]))
            near=next((a for a in marks if np.linalg.norm(np.mean(a,axis=0)[:2]-p)<3),None)
             # Thresholded anti-aliased contour expands the apparent radius. Profile-specific correction.
            item=[*p,max(1,radius-.65),color]
            if near is None:marks.append([item])
            else:near.append(item)
    return dict(fill=int(np.median(levels)),marks=[np.median(a,axis=0).tolist() for a in marks if len(a)>=max(3,len(ims)//8)],status='neutral_disk_texture_candidate')


def analyze(path,hz=24):
    meta=probe(path);w,h=meta['width'],meta['height'];duration=meta['duration']
    if not 5<=hz<=30 or duration>10 or w*h>640*480:raise ValueError('bounded spatial profile')
    ims=list(frames(path,w,h,hz,math.ceil(duration*hz),normalize_video=True));n=len(ims)
    if n<8 or n/hz<duration-2/hz:raise ValueError('insufficient coverage')
    regs=[]; cumulative=np.eye(3);previous=ims[0];broken=False
    for im in ims:
        reg=camera(previous,im) if not broken else {'status':'unknown','reason':'preceding_registration_gap'}
        if reg['status']!='unknown':
            reg['adjacent_matrix']=reg['matrix']
            cumulative=np.vstack([reg['matrix'],[0,0,1]])@cumulative
            reg['matrix']=cumulative[:2].tolist();reg['scale']=float(np.linalg.norm(cumulative[:2,0]));reg['angle_deg']=float(np.degrees(np.arctan2(cumulative[1,0],cumulative[0,0])))
        else:broken=True
        regs.append(reg);previous=im
    hues=find_hues(ims[0]); reasons=[]
    ir=dict(schema='mie.motion-ir/0.5',source_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),size=[w,h],fps=hz,frame_count=n,camera=regs,objects=[],relations=[],status='review_required',reasons=reasons,limits=['2-D similarity relative to first frame, not physical camera/depth.','Only neutral circular texture and up to four distinct hue disks; unseen geometry is hypothetical.','Residual layer motion may be parallax or independent animation; not uniquely identifiable.','Adjacent registration can accumulate drift; no loop closure or physical camera calibration.', 'No calibrated probabilities; source video not needed for rendering.'])
    if any(r['status']=='unknown' for r in regs):reasons.append('registration_gap');return ir
    if not 2<=len(hues)<=4:reasons.append('unsupported_palette');return ir
    all_masks=[masks(im,hues) for im in ims];bg=background_primitives(ims,regs);ir['background']=bg
    if len(bg['marks'])<8:reasons.append('unsupported_background_texture');return ir
    for j,hue in enumerate(hues):
        ds=[disk(ms[j],im) for im,ms in zip(ims,all_masks)];radius=np.array([d['r']/reg['scale'] if d else 0 for d,reg in zip(ds,regs)])
        nominal=float(np.percentile(radius,80)); good=[i for i,d in enumerate(ds) if d and d['fill']>.81 and abs(radius[i]-nominal)<2.1]
        if len(good)<n*.55 or good[0]!=0 or good[-1]!=n-1 or max(np.diff(good),default=0)>round(hz*1.0):reasons.append('insufficient_visible_disk_geometry');continue
        local=[]
        for i in good:
            inv=cv2.invertAffineTransform(np.array(regs[i]['matrix']));local.append(inv[:,:2]@np.array([ds[i]['x'],ds[i]['y']])+inv[:,2])
        local=np.array(local); dense=np.stack([np.interp(np.arange(n),good,local[:,k]) for k in range(2)],axis=1)
        obj=dict(id=f'layer-{j+1}',hue=hue,radius=max(1,nominal-1.3),rgb=np.median([ds[i]['rgb'] for i in good],axis=0).astype(int).tolist(),local_keys=knots(dense),observed_frames=good,inferred_frames=sorted(set(range(n))-set(good)),observations=[dict(frame=i,geometry=d) for i,d in enumerate(ds)],status='bounded_disk_hypothesis')
        ir['objects'].append(obj)
    if len(ir['objects'])!=len(hues):return ir
    # Derive directed front/back evidence only when predicted disks overlap and one mask owns the intersection.
    orders=set()
    for j,a in enumerate(ir['objects']):
        for b in ir['objects'][j+1:]:
            support={a['id']:[],b['id']:[]}
            for i,reg in enumerate(regs):
                M=np.array(reg['matrix']);pred=[]
                for o in (a,b):
                    p=M[:,:2]@evaluate(o['local_keys'],i)+M[:,2];rad=o['radius']*reg['scale'];pred.append(cv2.circle(np.zeros((h,w),np.uint8),tuple(np.rint(p).astype(int)),round(rad),1,-1)>0)
                both=pred[0]&pred[1];area=both.sum()
                if area<30:continue
                frac=[float(all_masks[i][hues.index(o['hue'])][both].mean()) for o in (a,b)]
                if max(frac)>.72 and min(frac)<.20:support[(a,b)[int(frac[1]>frac[0])]['id']].append(dict(frame=i,overlap_px=int(area),ownership=frac))
            for front,back in ((a,b),(b,a)):
                ev=support[front['id']]
                if len(ev)>=2:
                    orders.add((back['id'],front['id']));ir['relations'].append(dict(kind='occlusion_order_candidate',front=front['id'],back=back['id'],evidence=ev,status='pixel_ownership_given_disk_hypothesis'))
    # Every inferred interval must have support for occlusion by some other layer, otherwise do not invent a fill.
    for o in ir['objects']:
        support={e['frame'] for rel in ir['relations'] if rel['back']==o['id'] for e in rel['evidence']}
        if any(not any(abs(i-j)<=2 for j in support) for i in o['inferred_frames']):reasons.append('unexplained_geometry_gap')
    remaining=[o['id'] for o in ir['objects']];order=[]
    while remaining:
        free=next((x for x in remaining if not any(a in remaining and b==x for a,b in orders)),None)
        if free is None:reasons.append('contradictory_layer_order');break
        order.append(free);remaining.remove(free)
    ir['layer_order']=order;ir['status']='candidate' if not reasons else 'review_required';return ir


def export(ir,out,source=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    if source is not None:
        from .evidence import build
        if hashlib.sha256(Path(source).read_bytes()).hexdigest()!=ir['source_sha256']:raise ValueError('evidence source mismatch')
        build(source,out/'evidence',hz=min(ir['fps'],24),budget=12,width=min(ir['size'][0],480))
        ep=out/'evidence/motion-ir.json';ir['evidence_link']={'path':'evidence/motion-ir.json','sha256':hashlib.sha256(ep.read_bytes()).hexdigest()}
    (out/'motion-ir.json').write_text(json.dumps(ir,indent=2,allow_nan=False),encoding='utf-8')
    if ir['status']!='candidate':return False
    scene={k:ir[k] for k in ('size','fps','frame_count','background','layer_order')};scene['camera_keys']=knots([np.array(r['matrix']).ravel() for r in ir['camera']],.12)
    scene['objects']=[{k:o[k] for k in ('id','radius','rgb','local_keys','inferred_frames')} for o in ir['objects']]
    (out/'layers.json').write_text(json.dumps(scene,indent=2),encoding='utf-8');return True


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--out',required=True);p.add_argument('--hz',type=int,default=24);p.add_argument('--with-evidence',action='store_true');a=p.parse_args();raise SystemExit(0 if export(analyze(a.video,a.hz),a.out,a.video if a.with_evidence else None) else 2)
