import json,hashlib,cv2,numpy as np
from rea_upgrade.spatial_layers import analyze,export,camera,evaluate
from rea_upgrade.render_layers import render,frame_at
from rea_upgrade.metrics import frames,spatial


def fixture(path,seed=23,texture=True):
    w,h=384,240;fps=24;n=72;rng=np.random.default_rng(seed);writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h));assert writer.isOpened();marks=[]
    for y in range(22,219,25):
        for x in range(22,363,25):
            marks.append((x+int(rng.integers(-4,5)),y+int(rng.integers(-4,5)),int(rng.integers(3,6)),int(rng.integers(125,200))))
    truth=[]
    for i in range(n):
        u=i/(n-1); zoom,theta,dx,dy=(.065,.05,19,-10) if seed==23 else (.035,-.037,-14,8);s=1+zoom*u;angle=theta*u;M=np.array([[s*np.cos(angle),-s*np.sin(angle),dx*u],[s*np.sin(angle),s*np.cos(angle),dy*u]])
        im=np.full((h,w,3),30,np.uint8)
        def disk(p,r,c):
            q=M[:,:2]@np.array(p)+M[:,2];cv2.circle(im,tuple(np.rint(q*16).astype(int)),round(r*s*16),c,-1,cv2.LINE_AA,shift=4)
        if texture:
            for x,y,r,c in marks:disk((x,y),r,(c,c,c))
        # Back disc crosses foreground disc. Front has smaller independent displacement (parallax-like).
        back=[75+175*u,112+8*np.sin(np.pi*u)];front=[169+.53*dx*u,94+.5*dy*u]
        disk(back,19,(210,125,38));disk(front,23,(40,190,235));writer.write(im);truth.append(dict(matrix=M.tolist(),back=back,front=front))
    writer.release();return truth


def test_camera_blank():
    im=np.full((120,160,3),30,np.uint8);assert camera(im,im)['status']=='unknown'


def test_spatial_roundtrip(tmp_path):
    p=tmp_path/'ref.mp4';truth=fixture(p);ir=analyze(p);assert ir['status']=='candidate',ir['reasons'];assert len(ir['objects'])==2;assert ir['relations'];assert any(o['inferred_frames'] for o in ir['objects'])
    m=np.array([r['matrix'] for r in ir['camera']]);target=np.array([r['matrix'] for r in truth]);assert np.max(np.abs(m[:,:,2]-target[:,:,2]))<2
    assert export(ir,tmp_path/'project',p);assert hashlib.sha256((tmp_path/'project'/ir['evidence_link']['path']).read_bytes()).hexdigest()==ir['evidence_link']['sha256'];scene=json.loads((tmp_path/'project/layers.json').read_text());assert render(tmp_path/'project',tmp_path/'out.mp4')==72
    a=list(frames(p,384,240,24,72));b=list(frames(tmp_path/'out.mp4',384,240,24,72));assert len(a)==len(b)==72
    assert np.mean([spatial(x,y)['ssim'] for x,y in zip(a,b)])>.90
    p.unlink();before=frame_at(scene,1.5);assert np.array_equal(before,frame_at(scene,1.5));scene['objects'][0]['rgb']=[255,0,80];assert not np.array_equal(before,frame_at(scene,1.5))


def test_no_texture_refuses(tmp_path):
    p=tmp_path/'blank.mp4';fixture(p,texture=False);ir=analyze(p);assert ir['status']=='review_required';assert not export(ir,tmp_path/'reject');assert not (tmp_path/'reject/layers.json').exists()


def test_second_camera_seed(tmp_path):
    p=tmp_path/'heldout.mp4';truth=fixture(p,seed=91);ir=analyze(p);assert ir['status']=='candidate',ir['reasons']
    m=np.array([r['matrix'] for r in ir['camera']]);target=np.array([r['matrix'] for r in truth]);assert np.max(np.abs(m[:,:,2]-target[:,:,2]))<2
    for o in ir['objects']:
        kind='front' if o['rgb'][0]>150 else 'back';observed=o['observed_frames'];pred=np.array([evaluate(o['local_keys'],i) for i in observed]);expected=np.array([truth[i][kind] for i in observed]);assert np.mean(np.linalg.norm(pred-expected,axis=1))<2
    assert export(ir,tmp_path/'project');render(tmp_path/'project',tmp_path/'rebuilt.mp4');a=list(frames(p,384,240,24,72));b=list(frames(tmp_path/'rebuilt.mp4',384,240,24,72));assert np.mean([spatial(x,y)['ssim'] for x,y in zip(a,b)])>.90


def test_unrelated_texture_refuses():
    rng=np.random.default_rng(1);a=rng.integers(0,255,(180,240),dtype=np.uint8);b=rng.integers(0,255,(180,240),dtype=np.uint8);assert camera(cv2.cvtColor(a,cv2.COLOR_GRAY2BGR),cv2.cvtColor(b,cv2.COLOR_GRAY2BGR))['status']=='unknown'
