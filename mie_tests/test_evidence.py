import json, tempfile, unittest, subprocess, hashlib, wave
from pathlib import Path
import cv2, numpy as np
from rea_upgrade.evidence import build, choose


def fixture(root, audio=True, shift=0):
    root=Path(root); silent=root/'silent.mp4'; out=root/'av.mp4'
    fps=20; w=cv2.VideoWriter(str(silent),cv2.VideoWriter_fourcc(*'mp4v'),fps,(160,90))
    if not w.isOpened(): raise RuntimeError('cannot encode fixture')
    for i in range(80):
        frame=np.full((90,160,3),20,np.uint8)
        if 23<=i<26: frame[:]=(40,200,245)
        cv2.rectangle(frame,(5+i,35),(25+i,55),(220,110,60),-1)
        w.write(frame)
    w.release()
    if not audio: return silent
    sr=16000; x=np.zeros(sr*4,np.float32)
    for t in (1.15,2.6):
        a=int(t*sr); n=480; x[a:a+n]=.75*np.sin(2*np.pi*800*np.arange(n)/sr)*np.exp(-np.arange(n)/160)
    wav=root/'audio.wav'
    with wave.open(str(wav),'wb') as f: f.setnchannels(1);f.setsampwidth(2);f.setframerate(sr);f.writeframes((x*32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(silent),'-itsoffset',str(shift),'-i',str(wav),'-c:v','copy','-c:a','aac',str(out)],check=True)
    return out

class EvidenceTest(unittest.TestCase):
    def test_av_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=fixture(tmp); out=Path(tmp)/'result'; r=build(p,out,hz=20,budget=8,width=160)
            self.assertTrue(r['coverage']['complete']); self.assertEqual(len(r['assets']),8)
            self.assertEqual(r['audio']['status'],'measured')
            for t in (1.15,2.6): self.assertLess(min(abs(a['t']-t) for a in r['audio']['events']),.065)
            self.assertLessEqual(min(abs(a['t']-1.15) for a in r['assets']),.05+1e-8)
            self.assertTrue(any(abs(e['t']-1.15)<.06 and e['nearest_audio_delta_s'] is not None for e in r['events']))
            for a in r['assets']: self.assertEqual(hashlib.sha256((out/a['path']).read_bytes()).hexdigest(),a['sha256'])
            for mode,num in [('text',0),('images',8),('video',1)]:
                m=json.loads((out/f'input-{mode}.json').read_text());self.assertEqual(len(m['attachments']),num);self.assertTrue(m['not_uploaded'])
            self.assertEqual(r['inferences'],[])
            print('AV EVIDENCE',json.dumps({'selected':[a['t'] for a in r['assets']],'uniform':np.rint(np.linspace(0,79,8)).astype(int).__truediv__(20).tolist(),'audio':[a['t'] for a in r['audio']['events']],'events':r['events']}))
    def test_no_audio_and_partial(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=fixture(tmp,audio=False); out=Path(tmp)/'result'; r=build(p,out,hz=10,budget=1,width=160,max_seconds=1)
            self.assertEqual(r['audio']['status'],'absent');self.assertFalse(r['coverage']['complete']);self.assertEqual(len(r['assets']),1)
            with self.assertRaises(FileExistsError): build(p,out)
            with self.assertRaises(ValueError): build(p,Path(tmp)/'bad',budget=0)
    def test_shifted_audio(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=fixture(tmp,shift=.4); r=build(p,Path(tmp)/'result',hz=10,budget=8,width=160)
            self.assertEqual(r['audio']['status'],'measured'); self.assertLess(min(abs(a['t']-1.55) for a in r['audio']['events']),.07)
            self.assertTrue(all(e['nearest_audio_delta_s'] is None for e in r['events']))
    def test_selection_budget_and_coverage(self):
        for n in (1,2,8,100):
            rows=[{'t':i/10,'change':0} for i in range(n)]
            for budget in (1,2,7,96):
                p=choose(rows,budget,{'events':[]},10);self.assertEqual(len(p),min(n,budget));self.assertIn(0,p)
                if budget>1:self.assertIn(n-1,p)

if __name__=='__main__': unittest.main()
