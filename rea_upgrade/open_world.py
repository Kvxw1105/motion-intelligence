"""Bounded open-set motion discovery; a fit is a candidate, never source recovery."""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
import cv2
import numpy as np
from scipy.optimize import least_squares
from .metrics import probe, frames
from .evidence import build
from .director import normalize_upstream, digest


def chroma_mask(im):
    rgb=im.astype(np.int16)
    return (rgb.max(2)-rgb.min(2)>55)&(rgb.min(2)<200)


def curve_samples(im):
    m=chroma_mask(im); h,w=m.shape
    yy,xx=np.where(m)
    if len(xx)<w*.4 or len(xx)>h*w*.12: return None
    lo,hi=int(xx.min()),int(xx.max())
    if hi-lo<w*.5: return None
    samples=[]; spread=[]
    for x in range(lo,hi+1):
        y=np.flatnonzero(m[:,x])
        if len(y): samples.append((x,float(np.median(y)))); spread.append(int(y[-1]-y[0]))
    if len(samples)<.85*(hi-lo+1) or np.quantile(spread,.95)>max(8,h*.045): return None
    chroma=im.max(2).astype(np.int16)-im.min(2)
    core=m&(chroma>=np.quantile(chroma[m],.9))
    return np.array(samples), np.median(im[core],axis=0), (lo,hi)


def wave(p,u,t):
    c,a,k,omega,phi=p
    return c+a*np.sin(k*u+omega*t+phi)


def discover(images,hz):
    """Fit even frames and every third column; hold out odd frames and a disjoint column offset."""
    n=len(images)
    if n<12 or not 1<=hz<=60: return {'status':'unknown','reason':'insufficient_temporal_evidence'}
    h,w=images[0].shape[:2]
    if any(im.shape!=images[0].shape for im in images): raise ValueError('inconsistent frame shapes')
    ss=[curve_samples(im) for im in images]
    if any(x is None for x in ss): return {'status':'unknown','reason':'not_a_single_supported_chromatic_curve','supported_candidate':'traveling_wave'}
    lo,hi=np.median([x[2] for x in ss[::2]],axis=0)
    if max(abs(s[2][0]-lo)+abs(s[2][1]-hi) for s in ss)>w*.04: return {'status':'unknown','reason':'unstable_domain'}
    domain=float(hi-lo)
    def points(indices, parity):
        out=[]
        for i in indices:
            a=ss[i][0][parity::3]; out.extend(((x-lo)/domain,i/hz,y) for x,y in a)
        return np.asarray(out)
    tr=points(range(0,n,2),0); te=points(range(1,n,2),1)
    u,t,y=tr.T; a0=(np.quantile(y,.99)-np.quantile(y,.01))/2; c0=np.median(y)
    if a0<h*.025: return {'status':'unknown','reason':'insufficient_curve_amplitude'}
    # Fit each initial frame to a frequency grid, then estimate time-phase slope.
    first=ss[0][0]; x=(first[:,0]-lo)/domain; z=first[:,1]
    best=None
    for k in np.linspace(2,18,65):
        M=np.column_stack([np.ones_like(x),np.sin(k*x),np.cos(k*x)])
        coef=np.linalg.lstsq(M,z,rcond=None)[0]; err=np.mean((M@coef-z)**2)
        if best is None or err<best[0]: best=(err,k,coef)
    k=best[1]; phases=[]
    for s in ss[::2]:
        x=(s[0][:,0]-lo)/domain; z=s[0][:,1]
        M=np.column_stack([np.ones_like(x),np.sin(k*x),np.cos(k*x)])
        coef=np.linalg.lstsq(M,z,rcond=None)[0]; phases.append(np.arctan2(coef[2],coef[1]))
    om,ph=np.polyfit(np.arange(len(phases))*2/hz,np.unwrap(phases),1)
    init=[c0,a0,k,float(np.clip(om,-19,19)),float((ph+np.pi)%(2*np.pi)-np.pi)]
    res=least_squares(lambda p:wave(p,u,t)-y,init,bounds=([0,1,1,-20,-12],[h,h,24,20,12]),loss='soft_l1',max_nfev=120)
    p=res.x; e=wave(p,te[:,0],te[:,1])-te[:,2]; rmse=float(np.sqrt(np.mean(e**2)))
    # Compare against the fitted first-frame phase frozen in time (not full-frame SSIM).
    frozen=p.copy(); frozen[3]=0
    null=float(np.sqrt(np.mean((wave(frozen,te[:,0],te[:,1])-te[:,2])**2)))
    score={'heldout_curve_rmse_px':rmse,'heldout_frozen_phase_rmse_px':null,'train_points':len(tr),'holdout_points':len(te),'holdout_frames':n//2}
    if not res.success or rmse>max(1.8,h*.008) or null<max(3,2*rmse) or abs(p[3])<.05:
        return {'status':'unknown','reason':'fit_or_motion_gate_failed','metrics':score}
    # Axis box is a static geometric hypothesis, not read tick labels or semantics.
    dark=images[0].max(2)<105; ys=np.flatnonzero(dark.sum(1)>w*.5); xs=np.flatnonzero(dark.sum(0)>h*.5)
    box=[int(xs[0]),int(ys[0]),int(xs[-1]),int(ys[-1])] if len(xs)>=2 and len(ys)>=2 else None
    return {'status':'candidate','mechanism':'traveling_wave','parameters':{'center_y':float(p[0]),'amplitude_px':float(p[1]),'radians_per_domain':float(p[2]),'radians_per_second':float(p[3]),'phase_rad':float(p[4]),'x_domain':[float(lo),float(hi)]},'canvas':[w,h],'fps':hz,'frame_count':n,'color_bgr':np.median([s[1] for s in ss[::2]],axis=0).astype(int).tolist(),'axis_box_candidate':box,'metrics':score,'evidence_frames':{'fit':list(range(0,n,2)),'holdout':list(range(1,n,2))},'unknowns':['axis units and text','physical meaning','original animation implementation','other mechanisms with equivalent visible trajectories']}


def link_reports(source_sha, evidence_sha, upstream=None, stages=()):
    """Join reports only for the exact source; report assertions remain unverified."""
    up={'status':'not_supplied','shots':[],'global':{}}
    if upstream is not None:
        if upstream.get('source',{}).get('sha256_head')!=source_sha:
            raise ValueError('upstream source hash mismatch or absent')
        up=normalize_upstream(upstream); up['source_binding']='exact hash for sources <=64MiB'
    linked=[]; seen=set()
    for ir in stages:
        schema=ir.get('schema')
        if schema not in ('mie.motion-ir/0.3','mie.motion-ir/0.4','mie.motion-ir/0.5','director-ir/0.6') or schema in seen:
            raise ValueError('unknown or repeated stage schema')
        if schema=='director-ir/0.6':
            if ir.get('source_evidence_sha256')!=evidence_sha: raise ValueError('director evidence mismatch')
        elif ir.get('source_sha256')!=source_sha: raise ValueError('stage source mismatch')
        seen.add(schema)
        linked.append({'schema':schema,'sha256':digest(ir),'status':ir.get('status','unknown'),'context_only':True,
                       'reports':{k:ir[k] for k in ('objects','events','relations','camera','beats','limits','unknowns') if k in ir}})
    return up,linked


def model_packet(route,evidence,mode):
    if mode not in ('text','images','video'): raise ValueError('unsupported mode')
    if route['evidence_sha256']!=digest(evidence): raise ValueError('evidence mismatch')
    attachments=[] if mode=='text' else ([dict(kind='image',**a) for a in evidence['assets']] if mode=='images' else [{'kind':'video','sha256':route['source_sha256'],'local_source_required':True}])
    return {'schema':'mie-discovery-packet/0.7','mode':mode,'status':'not_dispatched','discovery':route,'evidence':evidence,'attachments':attachments,'instructions':'Distinguish measured evidence, candidate mechanisms, unknowns and creative decisions. Unknown does not authorize a renderer. Return editable source-independent code; use the wave recipe only for its supported profile. No model accuracy claim.'}


def analyze(path,out,hz=25,upstream=None,stages=()):
    path=Path(path); out=Path(out); out.mkdir(parents=True,exist_ok=False)
    info=probe(path); w,h=info['width'],info['height']
    if not 1<=hz<=30 or info['duration']>12 or max(w,h)>960 or path.stat().st_size>64*(1<<20): raise ValueError('bounded profile: <=12s, <=960px, <=30Hz')
    n=math.ceil(info['duration']*hz); ims=list(frames(path,w,h,hz,n,normalize_video=True))
    if len(ims)!=n: raise ValueError('incomplete decode')
    ev=build(path,out/'evidence',hz=min(hz,24),budget=8,width=240)
    source_sha=hashlib.sha256(path.read_bytes()).hexdigest(); ev_sha=digest(ev); up,linked=link_reports(source_sha,ev_sha,upstream,stages)
    route=discover(ims,hz); route.update(schema='motion-ir/discovery-0.7',source_sha256=source_sha,evidence_sha256=ev_sha,upstream=up,linked_stages=linked,clock='normalized video presentation grid',semantic_status='not_inferred',source_pixels_in_render=False)
    for mode in ('text','images','video'):
        (out/f'input-{mode}.json').write_text(json.dumps(model_packet(route,ev,mode),indent=2,allow_nan=False),encoding='utf-8')
    (out/'discovery.json').write_text(json.dumps(route,indent=2,allow_nan=False),encoding='utf-8')
    return route


def main():
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--out',required=True);p.add_argument('--hz',type=int,default=25);p.add_argument('--upstream');p.add_argument('--stage',action='append',default=[]);a=p.parse_args();r=analyze(a.video,a.out,a.hz,json.loads(Path(a.upstream).read_text()) if a.upstream else None,[json.loads(Path(p).read_text()) for p in a.stage]);print(r['status'],r.get('mechanism',r.get('reason')))
if __name__=='__main__': main()
