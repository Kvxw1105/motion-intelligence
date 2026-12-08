"""Controlled reference/remix experiment, not blind general-video inversion.
Reference uses the same original primitive library with independent authored timing;
compiler receives only decoded evidence and a human semantic brief, not timing truth.
"""
from pathlib import Path
import argparse, copy, json
import numpy as np
from .director import compile_director, dump, model_packet, validate
from .render_director import draw_scene, encode, render_at, ease, validate_layout
from .director_proof import proof
from .evidence import build
from .metrics import compare

THEME={'brand':'FIELDNOTE','headline':'From signal to clarity.','tagline':'A small workspace for the things that matter.','label':'Weekly signal','metric':'84.2','bg':[238,235,224],'ink':[37,48,43],'accent':[171,67,42],'card':[249,247,240],'muted':[96,106,99],'series':[.17,.36,.28,.52,.48,.69,.81]}
REMIX={'brand':'TIDE','headline':'Make room for focus.','tagline':'One calm view of your daily rhythm.','label':'Focus minutes','metric':'126','bg':[31,43,46],'ink':[238,234,218],'accent':[226,180,98],'card':[45,61,63],'muted':[183,195,188],'series':[.19,.28,.56,.41,.61,.56,.88]}

def brief():
    return {'theme':copy.deepcopy(THEME),'design':{'goal':'illustrate a concept UI, not an actual product claim','audience':'product teams','rationale':'one continuous signal carries attention from source to result','motion_language':'editorial, restrained, no scene replacement','typography':'Lato, local runtime font; editable labels','audio_identity':'short synthetic cues; no voice'},'beats':[{'job':'establish','intent':'introduce a signal','approx_start':0},{'job':'reveal','intent':'expand a persistent signal into a workspace','approx_start':2.0},{'job':'demonstrate','intent':'trace the data path','approx_start':4.6},{'job':'resolve','intent':'hold focus at the endpoint','approx_start':7.5}]}

def reference(t):
    # Authored timing is intentionally separate from the compiler's estimated cue anchors.
    q=[ease(t/1.4),ease((t-2.08)/1.96),ease((t-4.71)/2.20),ease((t-7.38)/.90)]
    return draw_scene(THEME,*q)

def run(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    ref=out/'reference.mp4';encode(ref,10,reference,[2.08,4.71,7.38]);ev=build(ref,out/'evidence',hz=10,budget=16,width=480)
    hint=brief();dump(out/'brief.json',hint)
    ir=compile_director(ev,hint);validate_layout(ir);dump(out/'director.json',ir)
    for mode in ('text','images','video'):dump(out/f'input-{mode}.json',model_packet(ir,mode))
    encode(out/'rebuilt.mp4',ir['duration'],lambda t:render_at(ir,t),[b['start'] for b in ir['beats'][1:]])
    alt=copy.deepcopy(ir);alt['theme']=copy.deepcopy(REMIX);validate_layout(alt);dump(out/'remix.json',alt)
    encode(out/'remix.mp4',alt['duration'],lambda t:render_at(alt,t),[b['start'] for b in alt['beats'][1:]])
    report=compare(ref,out/'rebuilt.mp4',out/'comparison',hz=12,width=480)
    summary={'comparison':report['means'],'samples':report['samples'],'coverage':report['coverage_gate'],'anchor_truth_s':[2.08,4.71,7.38],'anchors_s':[b['start'] for b in ir['beats'][1:]],'anchor_kinds':[b['anchor']['kind'] for b in ir['beats'][1:]],'anchor_mae_s':float(np.mean(np.abs(np.array([2.08,4.71,7.38])-np.array([b['start'] for b in ir['beats'][1:]])))),'reference_mode':'same original primitive vocabulary, independent timing; manual semantic hints; not a blind reconstruction','model_calls':0}
    for name,plan in [('rebuilt',ir),('remix',alt)]:
        record=proof(plan,out/f'{name}.mp4');dump(out/f'{name}-proof.json',record);summary[name+'_proof_pass']=record['passed']
    dump(out/'summary.json',summary);print(json.dumps(summary,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);run(p.parse_args().out)
