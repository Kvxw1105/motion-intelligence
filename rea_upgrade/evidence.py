"""Local, bounded evidence IR. All times are relative to first video sample."""
from __future__ import annotations
import argparse, hashlib, json, math, subprocess
from pathlib import Path
import cv2
import numpy as np
from .metrics import probe, frames


def audio_events(path, duration):
    """Audio onset proxy on container time, adjusted to video origin; not beat classification."""
    sr = 16000
    meta = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))
    vs = next(s for s in meta['streams'] if s['codec_type']=='video')
    a = next((s for s in meta['streams'] if s['codec_type']=='audio'), None)
    if a is None: return {'status':'absent','events':[]}
    try:
        offset = float(a['start_time']) - float(vs['start_time'])
        if not math.isfinite(offset) or abs(offset)>120: raise ValueError('invalid stream origin')
        raw = subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:a:0','-t',str(duration+max(0,-offset)),'-ac','1','-ar',str(sr),'-f','f32le','pipe:1'], timeout=60)
        x = np.frombuffer(raw,dtype='<f4'); hop=160; n=512
        if len(x)<n: return {'status':'too_short','events':[]}
        blocks=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]
        mag=np.abs(np.fft.rfft(blocks*np.hanning(n),axis=1)); rms=np.sqrt(np.mean(blocks**2,axis=1))
        flux=np.r_[0,np.maximum(0,np.diff(mag,axis=0)).sum(axis=1)]
        threshold=max(float(np.median(flux)+4*np.median(np.abs(flux-np.median(flux)))),float(np.max(flux)*.08),1e-7)
        candidates=np.flatnonzero((flux>=threshold)&(rms>1e-4))
        chosen=[]
        for i in sorted(candidates,key=lambda i:float(flux[i]),reverse=True):
            if all(abs(int(i)-j)>=10 for j in chosen): chosen.append(int(i))
        events=[{'t':round(i*hop/sr+n/(2*sr)+offset,4),'kind':'audio_onset_candidate','strength':round(float(flux[i]/max(flux.max(),1e-7)),4)} for i in sorted(chosen) if 0<=i*hop/sr+n/(2*sr)+offset<duration]
        return {'status':'measured','stream_offset_s':offset,'events':events,'peak_dbfs':round(20*math.log10(max(float(np.max(np.abs(x))),1e-8)),2),'method':'positive spectral flux, 10ms hop, 32ms window'}
    except (subprocess.SubprocessError,KeyError,ValueError) as e:
        return {'status':'unavailable','reason':type(e).__name__,'events':[]}


def describe(im,prev):
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    rgb=cv2.cvtColor(im,cv2.COLOR_BGR2RGB).reshape(-1,3)
    q=(rgb.astype(np.int32)//32); idx=q[:,0]*64+q[:,1]*8+q[:,2]
    counts=np.bincount(idx,minlength=512); top=np.argsort(-counts)[:3]
    palette=[{'rgb':np.round(rgb[idx==j].mean(0)).astype(int).tolist(),'fraction':round(float(counts[j]/len(rgb)),4)} for j in top if counts[j]]
    edge=cv2.Canny(gray,50,150)>0
    d={'palette':palette,'luma_mean':round(float(gray.mean()/255),4),'edge_fraction':round(float(edge.mean()),4)}
    if prev is not None:
        diff=cv2.absdiff(prev,gray); flow=cv2.calcOpticalFlowFarneback(prev,gray,None,.5,3,15,3,5,1.2,0)
        speed=np.linalg.norm(flow,axis=2); active=speed>.5
        d.update(change=round(float(diff.mean()/255),4),changed_fraction=round(float((diff>24).mean()),4),motion_fraction=round(float(active.mean()),4),flow_xy_px=np.round(np.median(flow[active],axis=0),3).tolist() if active.any() else [0.,0.])
    return gray,d


def choose(rows,budget,audio,hz):
    """Reserve uniform coverage; spend remaining slots on visual and audio events."""
    n=len(rows); budget=min(n,budget)
    uniform=set(np.rint(np.linspace(0,n-1,budget)).astype(int).tolist())
    picks={int(i):{'coverage'} for i in np.rint(np.linspace(0,n-1,max(2,budget//2))).astype(int)}
    if budget==1: picks={0:{'coverage'}}
    ranked=[]
    for i,r in enumerate(rows):
        ranked.append((r.get('change',0)+.25*r.get('changed_fraction',0),i,'visual_change'))
    for ev in audio['events']:
        i=min(n-1,max(0,round(ev['t']*hz))); ranked.append((.15+.5*ev['strength'],i,'audio_onset'))
    for score,i,why in sorted(ranked,reverse=True):
        if score<=.008: continue
        if i in picks: picks[i].add(why); continue
        if len(picks)>=budget: continue
        if any(abs(i-j)<=1 for j in picks): continue
        picks[i]={why}
    for i in sorted(uniform):
        if len(picks)>=budget: break
        picks.setdefault(i,{'coverage'})
    for i in range(n):
        if len(picks)>=budget: break
        picks.setdefault(i,{'coverage'})
    return {i:sorted(why) for i,why in sorted(picks.items())}


def build(path,out,hz=10,budget=12,width=240,max_seconds=60):
    if not 1<=hz<=24 or not 1<=budget<=96 or not 64<=width<=480 or not 0<max_seconds<=120: raise ValueError('invalid limits')
    path=Path(path); out=Path(out)
    if out.exists(): raise FileExistsError('Choose a new output directory')
    info=probe(path); duration=min(max_seconds,info['duration']); h=max(2,round(width*info['height']/info['width']/2)*2)
    if h>960: raise ValueError('frame height too large')
    n=math.ceil(duration*hz); rows=[]; prev=None
    for i,im in enumerate(frames(path,width,h,hz,n,normalize_video=True)):
        prev,d=describe(im,prev); rows.append({'id':f'f{i:05d}','t':round(i/hz,6),**d})
    if not rows: raise ValueError('no frames decoded')
    audio=audio_events(path,duration); picks=choose(rows,budget,audio,hz)
    out.mkdir(parents=True); (out/'frames').mkdir()
    assets=[]; panels=[]
    for i,im in enumerate(frames(path,width,h,hz,n,normalize_video=True)):
        if i not in picks: continue
        rel=f"frames/{rows[i]['id']}.jpg"; p=out/rel
        if not cv2.imwrite(str(p),im): raise IOError('frame write failed')
        assets.append({'id':rows[i]['id'],'t':rows[i]['t'],'path':rel,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'reasons':picks[i]})
        tile=cv2.resize(im,(200,max(2,round(200*h/width)))); tile=cv2.copyMakeBorder(tile,22,0,0,0,cv2.BORDER_CONSTANT,value=(25,25,25)); cv2.putText(tile,f"{rows[i]['t']:.2f}s {','.join(picks[i])[:19]}",(4,15),cv2.FONT_HERSHEY_SIMPLEX,.39,(255,255,255),1,cv2.LINE_AA); panels.append(tile)
    if len(assets)!=len(picks): raise RuntimeError('second decode missing selected frames')
    while len(panels)%3: panels.append(np.zeros_like(panels[0]))
    cv2.imwrite(str(out/'contact.jpg'),np.vstack([np.hstack(panels[i:i+3]) for i in range(0,len(panels),3)]))
    visual_events=[{'t':r['t'],'frame_id':r['id'],'kind':'visual_change_candidate','change':r['change']} for r in rows if r.get('change',0)>.12]
    for e in visual_events:
        near=min(audio['events'],key=lambda a:abs(a['t']-e['t']),default=None)
        e['nearest_audio_delta_s']=round(near['t']-e['t'],4) if near and abs(near['t']-e['t'])<=.25 else None
    ir={'schema':'motion-ir/evidence-0.2','source':{'name':path.name,**info},'clock':{'unit':'seconds','basis':'normalized video presentation grid','hz':hz},'coverage':{'requested_s':duration,'samples':len(rows),'expected':n,'complete':len(rows)>=n-1 and duration>=info['duration']},'sample_size':[width,h],'observations':rows,'audio':audio,'events':visual_events,'assets':assets,'inferences':[],'unknowns':['object identities','original easing and camera/subject separation','layer structure','typography and semantic intent','audio onset type and causal link'],'limitations':['Sampling can miss sub-grid changes. Flow is a proxy, not object tracking. Audio events are candidates, not beats. Nearest time is not causation. Streams with unknown start times are not aligned.']}
    (out/'motion-ir.json').write_text(json.dumps(ir,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    for mode in ('text','images','video'):
        prompt={'profile':mode,'ir':'motion-ir.json','instruction':'Separate observations, hypotheses and unknowns. Cite frame IDs or time ranges. Do not infer original code from appearance alone. Produce editable scene/beat hypotheses and ask for missing evidence.', 'attachments':[] if mode=='text' else ([{'kind':'image',**a} for a in assets] if mode=='images' else [{'kind':'video','local_source_required':True,'name':path.name}]),'not_uploaded':True}
        (out/f'input-{mode}.json').write_text(json.dumps(prompt,indent=2,ensure_ascii=False),encoding='utf-8')
    return ir


def main():
    p=argparse.ArgumentParser();p.add_argument('video');p.add_argument('--out',required=True);p.add_argument('--hz',type=int,default=10);p.add_argument('--budget',type=int,default=12);p.add_argument('--width',type=int,default=240);p.add_argument('--max-seconds',type=float,default=60)
    a=p.parse_args(); ir=build(a.video,a.out,a.hz,a.budget,a.width,a.max_seconds); print(json.dumps({'coverage':ir['coverage'],'assets':len(ir['assets']),'audio':ir['audio']['status']}))
if __name__=='__main__': main()
