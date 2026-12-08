"""Decoded proof with plan/video hashes; not a semantic or aesthetic oracle."""
import argparse, hashlib, math
from pathlib import Path
import numpy as np
from .metrics import probe, frames
from .director import digest, load, dump
from .render_director import validate_layout

def file_hash(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()

def proof(ir,video,hz=12):
    validate_layout(ir); meta=probe(video); duration=ir['duration']; rows=[]; prev=None
    for i,a in enumerate(frames(video,480,270,hz,math.ceil(duration*hz),normalize_video=True)):
        t=i/hz
        if prev is not None:rows.append((t,float(np.abs(a.astype('float32')-prev.astype('float32')).mean()/255)))
        prev=a
    holds=[]
    for b in ir['beats']:
        values=[v for t,v in rows if b['motion_end']+1/hz<=t<b['end']]
        holds.append({'beat':b['id'],'count':len(values),'max_pixel_delta':max(values) if values else None,'passed':bool(values) and max(values)<.006})
    checks={'duration':abs(meta['duration']-duration)<.1,'geometry':meta['width']==960 and meta['height']==540,'coverage':len(rows)+1>=math.ceil(duration*hz)-1,'holds':all(x['passed'] for x in holds)}
    return {'schema':'director-proof/0.6','ir_sha256':digest(ir),'video_sha256':file_hash(video),'sample_hz':hz,'decoded_samples':len(rows)+1,'holds':holds,'checks':checks,'passed':all(checks.values()),'limitations':['Hold stability is a pixel proxy, not reading comprehension or aesthetic quality.','Audio perceptual quality and actual mobile viewing are unverified.']}

def fresh(proof_record,ir,video): return proof_record['ir_sha256']==digest(ir) and proof_record['video_sha256']==file_hash(video)

def main():
    p=argparse.ArgumentParser();p.add_argument('director');p.add_argument('video');p.add_argument('--out',required=True);a=p.parse_args();dump(a.out,proof(load(a.director),a.video))
if __name__=='__main__':main()
