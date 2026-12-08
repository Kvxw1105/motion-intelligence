import cv2,numpy as np
from rea_upgrade.scene_graph import analyze,export,detect,track_frames
from rea_upgrade.render_scene import render,frame_at
from rea_upgrade.metrics import frames,spatial
import json


def fixture(path,mode='relay'):
    w,h=320,180;fps=24;n=96;bg=(23,25,28);writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h));assert writer.isOpened()
    for i in range(n):
        im=np.full((h,w,3),bg,np.uint8); blue=(220,145,45);gold=(40,195,235)
        if mode=='relay':
            # Two same-color shapes cross in x at separate y; short missing run for circle.
            if i<48:
                x=round(35+125*(i/47)**2);cv2.rectangle(im,(x-17,53),(x+17,71),blue,-1)
            if not 33<=i<38:
                x=round(220-175*i/95);cv2.circle(im,(x,124),13,blue,-1)
            if i>=48:
                x=round(160+110*(1-((95-i)/47)**2));cv2.circle(im,(x,62),12,gold,-1)
        elif mode=='merge':
            cv2.circle(im,(round(55+2.2*i),90),16,blue,-1);cv2.circle(im,(round(265-2.2*i),90),16,blue,-1)
        elif mode=='morph':
            x=70+i; cv2.rectangle(im,(x-18,65),(x+18,87),blue,-1) if i<48 else cv2.circle(im,(x,76),16,blue,-1)
        writer.write(im)
    writer.release()


def test_relay(tmp_path):
    p=tmp_path/'ref.mp4';fixture(p);ir=analyze(p);assert ir['status']=='candidate',ir['events'];assert len(ir['objects'])==3
    handoffs=[e for e in ir['relations'] if e['kind']=='visual_handoff_candidate'];assert len(handoffs)==1 and handoffs[0]['status']=='hypothesis_not_causality';assert handoffs[0]['frame']==48
    assert any(e['kind']=='horizontal_order_swap' for e in ir['relations']);assert any(e['kind']=='observation_gap' and e['gap_frames']==5 for e in ir['relations'])
    circle=max(ir['objects'],key=lambda o:len(o['observations']));assert len(circle['segments'])==2
    assert all(o['holdout_samples']>0 for o in ir['objects']);assert export(ir,tmp_path/'project');assert render(tmp_path/'project',tmp_path/'out.mp4')==96
    a=list(frames(p,320,180,24,96));b=list(frames(tmp_path/'out.mp4',320,180,24,96));assert len(a)==len(b)==96; assert np.mean([spatial(x,y)['ssim'] for x,y in zip(a,b)])>.95
    s=json.loads((tmp_path/'project/scene.json').read_text());assert np.array_equal(frame_at(s,1.3),frame_at(s,1.3));assert not any('observations' in o for o in s['objects'])


def test_merge_abstains(tmp_path):
    p=tmp_path/'ref.mp4';fixture(p,'merge');ir=analyze(p);assert ir['status']=='review_required';assert any(e['kind'] in ('unresolved_merge','unresolved_geometry','ambiguous_association') for e in ir['events']);assert not export(ir,tmp_path/'project');assert not (tmp_path/'project/scene.json').exists()


def test_morph_not_assumed(tmp_path):
    p=tmp_path/'ref.mp4';fixture(p,'morph');ir=analyze(p);assert ir['status']=='review_required';assert any(not s['shape_consistent'] for o in ir['objects'] for s in o['segments']) or ir['events']


def test_identity_ambiguity():
    def d(x):return dict(x=x,y=50.,w=20.,h=20.,angle=0.,shape='circle',rgb=[20,140,220],area=300.,bbox=[x-10,40,20,20],fill=.8,color_spread=0.)
    tracks,events=track_frames([[d(30),d(70)],[d(40),d(60)],[d(50)]])
    assert any(e['kind'] in ('ambiguous_association','unresolved_merge') for e in events)


def test_editable_and_linked_evidence(tmp_path):
    import hashlib
    p=tmp_path/'ref.mp4';fixture(p);ir=analyze(p);out=tmp_path/'project';assert export(ir,out,p)
    ep=out/ir['evidence_link']['path'];assert hashlib.sha256(ep.read_bytes()).hexdigest()==ir['evidence_link']['sha256']
    s=json.loads((out/'scene.json').read_text());before=frame_at(s,.5);p.unlink();assert np.array_equal(before,frame_at(s,.5))
    s['objects'][0]['segments'][0]['rgb']=[255,0,100];assert not np.array_equal(before,frame_at(s,.5))
