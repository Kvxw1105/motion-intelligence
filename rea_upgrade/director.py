"""Director contract: evidence is not creative intent. Local, no model calls."""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path

RECIPES = {
    'establish': {'mechanism':'signal_seed','job':'establish a focal carrier','hold':0.35},
    'reveal': {'mechanism':'expand_panel','job':'carry the seed into a workspace','hold':0.45},
    'demonstrate': {'mechanism':'trace_path','job':'reveal a data path by progress','hold':0.5},
    'resolve': {'mechanism':'pin_result','job':'move focus to the endpoint and hold','hold':1.2},
}
FIELDS = ('motion','text','layers','vlm','camera_path','keyframes','deterministic')

def load(path): return json.loads(Path(path).read_text(encoding='utf-8'))
def digest(data): return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def dump(path,data): Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')

def normalize_upstream(b):
    """Pass through known rea-video breakdown fields; no claims of model verification."""
    if not b: return {'status':'not_supplied','shots':[],'global':{}}
    result=[]
    for s in b.get('shots',[]):
        a,z=float(s['start']),float(s['end'])
        if not math.isfinite(a+z) or not 0<=a<z: raise ValueError('invalid upstream shot')
        result.append({'id':str(s.get('id',len(result))), 'start':a,'end':z,
                       'reports':{k:s[k] for k in FIELDS if s.get(k) is not None},
                       'status':'upstream_report_not_independently_verified'})
    return {'status':'supplied','sha256':digest(b),'shots':result,'global':{k:b[k] for k in ('audio','speech','global_layers','whole_video_vlm','rhythm','analysis') if k in b}}

def compile_director(evidence,brief,upstream=None):
    if evidence.get('schema')!='motion-ir/evidence-0.2': raise ValueError('unsupported evidence schema')
    if not evidence.get('coverage',{}).get('complete'): raise ValueError('incomplete evidence coverage')
    duration=float(evidence['source']['duration']); hz=float(evidence['clock']['hz'])
    if not math.isfinite(duration) or not 4<=duration<=120 or not 1<=hz<=24: raise ValueError('unsupported duration or clock')
    obs=evidence['observations']; assets=evidence['assets']; audio=evidence.get('audio',{})
    sem=brief['beats']; jobs=[x['job'] for x in sem]
    if jobs!=list(RECIPES): raise ValueError('unsupported recipe sequence; manual review required')
    if float(sem[0]['approx_start'])!=0: raise ValueError('first beat must start at zero')
    times=[0.]; anchors=[{'kind':'authored_start','t':0.}]
    for s in sem[1:]:
        guess=float(s['approx_start']); window=float(s.get('window',.4))
        if not math.isfinite(guess+window) or not 0<window<=.8 or not times[-1]+.6<guess<duration-.5: raise ValueError('invalid beat hint')
        candidates=[a for a in audio.get('events',[]) if abs(a['t']-guess)<=window and a['t']>times[-1]+.6] if audio.get('status')=='measured' else []
        if candidates:
            best=min(candidates,key=lambda x:abs(x['t']-guess)); t=round(float(best['t']),3); anchor={'kind':'audio_onset_candidate','t':t,'event':best,'meaning':'timing anchor, not causal proof'}
        else:
            candidates=[x for x in obs if abs(x['t']-guess)<=window and x['t']>times[-1]+.6 and x.get('change',0)>.012]
            if candidates:
                best=max(candidates,key=lambda x:x['change']); t=round(float(best['t']),3); anchor={'kind':'visual_change_candidate','t':t,'frame_id':best['id']}
            else: t=guess; anchor={'kind':'manual_unconfirmed','t':t}
        if not times[-1]+.6<t<duration-.5: raise ValueError('conflicting timing')
        times.append(t); anchors.append(anchor)
    times.append(duration); up=normalize_upstream(upstream); beats=[]
    for i,s in enumerate(sem):
        a,z=times[i:i+2]; recipe=RECIPES[s['job']]; hold=min(recipe['hold'],(z-a)*.35)
        refs=[{'id':x['id'],'t':x['t'],'sha256':x['sha256']} for x in assets if a<=x['t']<z]
        if not refs: refs=[{k:x[k] for k in ('id','t','sha256')} for x in sorted(assets,key=lambda x:abs(x['t']-(a+z)/2))[:1]]
        if not refs: raise ValueError('missing frame evidence')
        beats.append({'id':f'b{i+1}','job':s['job'],'intent':s['intent'],'intent_origin':'author_annotation', 'start':a,'end':z,'anchor':anchors[i],'recipe':recipe['mechanism'],'carrier':'signal','motion_end':round(z-hold,3),'hold_s':hold,'frame_refs':refs,'upstream_shot_ids':[x['id'] for x in up['shots'] if x['start']<z and x['end']>a], 'continuity':None if i==0 else {'from':f'b{i}','mode':'authored_carry','identity':'signal','status':'design_choice_not_recovered_causality'}, 'proof_times':[a,round((a+z-hold)/2,3),round(z-hold,3)]})
    ir={'schema':'director-ir/0.6','source_evidence_sha256':digest(evidence),'duration':duration,'canvas':[960,540],'design':brief['design'],'theme':brief['theme'],'beats':beats,'upstream':up,'unknowns':list(evidence.get('unknowns',[]))+['Original code, exact geometry, typography and intent cannot be inferred by this compiler.','Recipe selection is constrained to author-annotated jobs.'],'asset_policy':'original vector primitives only; no source pixels in renderer','status':'authored_hypothesis_not_model_verified'}
    validate(ir); return ir

def validate(ir):
    if ir.get('schema')!='director-ir/0.6' or ir.get('canvas')!=[960,540]: raise ValueError('unsupported director schema/canvas')
    beats=ir['beats']; expected=[v['mechanism'] for v in RECIPES.values()]
    if [b['recipe'] for b in beats]!=expected: raise ValueError('invalid recipe order')
    last=0.
    for i,b in enumerate(beats):
        a,z,m=map(float,(b['start'],b['end'],b['motion_end']))
        if not all(map(math.isfinite,(a,z,m))) or abs(a-last)>1e-6 or not a<m<z or z-a<.6: raise ValueError('bad timeline')
        if i and (b.get('continuity') or {}).get('from')!=beats[i-1]['id']: raise ValueError('broken carrier handoff')
        if b.get('carrier')!='signal' or not b['frame_refs']: raise ValueError('missing carrier/evidence')
        last=z
    if abs(last-ir['duration'])>1e-6: raise ValueError('duration mismatch')
    theme=ir['theme'];
    for k,limit in {'brand':16,'headline':36,'metric':12,'label':24,'tagline':60}.items():
        if not isinstance(theme[k],str) or not 1<=len(theme[k])<=limit or not theme[k].isascii() or any(ord(c)<32 for c in theme[k]): raise ValueError(f'unsupported text: {k}')
    for k in ('bg','ink','accent','card','muted'):
        v=theme[k]
        if not isinstance(v,list) or len(v)!=3 or any(type(x)!=int or not 0<=x<=255 for x in v): raise ValueError('invalid color')
    values=theme['series'];
    if len(values)!=7 or any(not isinstance(x,(float,int)) or not math.isfinite(x) or not .08<=x<=.92 for x in values): raise ValueError('invalid data series')
    return True

def model_packet(ir,mode):
    if mode not in ('text','images','video'): raise ValueError('unsupported mode')
    return {'mode':mode,'director_ir_sha256':digest(ir),'input_policy':'Use same brief, evidence and total budget in paired trials; no hidden source parameters.', 'beats':[{'id':b['id'],'intent':b['intent'],'recipe':b['recipe'],'start':b['start'],'end':b['end'],'frame_refs':b['frame_refs']} for b in ir['beats']], 'attachment_policy':{'text':'none','images':'verified source evidence frames only','video':'authorized source clip only'}[mode],'output_contract':'Return editable project and declared dependencies; render before evaluation. Separate inferred mechanisms from design choices.','status':'not_dispatched'}

def main():
    p=argparse.ArgumentParser();p.add_argument('evidence');p.add_argument('brief');p.add_argument('--upstream');p.add_argument('--out',required=True);a=p.parse_args();out=Path(a.out);out.mkdir(parents=True,exist_ok=False);ir=compile_director(load(a.evidence),load(a.brief),load(a.upstream) if a.upstream else None);dump(out/'director.json',ir)
    for mode in ('text','images','video'): dump(out/f'input-{mode}.json',model_packet(ir,mode))
if __name__=='__main__': main()
