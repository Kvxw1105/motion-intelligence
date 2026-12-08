"""Prepare paired model evaluation inputs. Never dispatch to a provider."""
from pathlib import Path
import argparse
from .director import load,dump,digest
from .director_proof import file_hash

def prepare(root,mode='images',input_cap=12000,output_cap=8000):
    root=Path(root);ir=load(root/'director.json');ev=load(root/'evidence/motion-ir.json');brief=load(root/'brief.json')
    if digest(ev)!=ir['source_evidence_sha256']:raise ValueError('evidence mismatch')
    if mode not in ('text','images','video') or not (0<input_cap<=100000 and 0<output_cap<=30000):raise ValueError('invalid trial budget')
    common=[]
    if mode=='images':
        for a in ev['assets']:
            p=(root/'evidence'/a['path']).resolve(); base=(root/'evidence').resolve()
            if not p.is_relative_to(base) or file_hash(p)!=a['sha256']:raise ValueError('asset hash mismatch')
            common.append({'path':str(p.relative_to(root.resolve())),'sha256':a['sha256']})
    elif mode=='video':common.append({'path':'reference.mp4','sha256':file_hash(root/'reference.mp4')})
    else:common.append({'path':'text-observations.json','status':'must supply neutral transcript before execution'})
    return {'schema':'mie-model-trial/0.6','status':'not_run','mode':mode,'common_attachments':common,'brief_sha256':digest(brief),'task':'Create editable code for the same fictional product motion sequence, then adapt to a new product without using reference video as a rendering asset.','arms':[{'id':'A','context':'common brief and raw attachment(s)'},{'id':'B','context':'A plus V0.2 measurement evidence','sha256':digest(ev)},{'id':'C','context':'B plus Director IR and compatible recipes','sha256':digest(ir)}],'budget':{'input_token_cap':input_cap,'output_token_cap':output_cap,'render_attempt_cap':2,'required':'same model/version/settings; count actual provider tokens including visual inputs; refuse over-budget arms, do not silently truncate'},'evaluation':{'blind_order':'randomize artifact labels outside authoring session','criteria':['subject and text correctness','boundary continuity','readable hold','motion timing and reference error','source-independent render','editable theme adaptation','aesthetic judgment from independent reviewers'],'record':['actual tokens and costs','render attempts','output hashes','failure timecodes','human ratings and limitations']},'warnings':['Same caps are not proof of equal actual token usage.','Recipe-constrained reference is not an unseen general benchmark.','No model invoked; no measured uplift.','B and C must not receive generator truth or reference source.','Separate real model evaluation from deterministic reconstruction.']}

def main():
    p=argparse.ArgumentParser();p.add_argument('experiment');p.add_argument('--mode',choices=['text','images','video'],default='images');p.add_argument('--out',required=True);a=p.parse_args();dump(a.out,prepare(a.experiment,a.mode))
if __name__=='__main__':main()
