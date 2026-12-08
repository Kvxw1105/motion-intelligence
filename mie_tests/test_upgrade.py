import json, tempfile, unittest
from pathlib import Path
import cv2,numpy as np
from rea_upgrade.metrics import compare
from rea_upgrade.calibrate import optimize,calibrate


def video(path,mode='reference',n=30):
    w=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),10,(160,96))
    assert w.isOpened()
    for i in range(n):
        f=np.zeros((96,160,3),np.uint8); j=i if mode=='reference' else (0 if mode=='static' else max(0,i-5)); x=10+3*j
        cv2.rectangle(f,(x,24),(x+24,49),(220,170,80),-1); cv2.circle(f,(x+12,36),5,(0,0,0),-1); w.write(f)
    w.release()

class Tests(unittest.TestCase):
    def test_real_video_comparison(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); r=p/'r.mp4'; delayed=p/'delay.mp4'; static=p/'static.mp4'; short=p/'short.mp4'
            video(r); video(delayed,'delay'); video(static,'static'); video(short,n=12)
            same=compare(r,r,p/'same',5,160); delay=compare(r,delayed,p/'delay',5,160); still=compare(r,static,p/'still',5,160); clipped=compare(r,short,p/'short',5,160)
            self.assertAlmostEqual(same['means']['ssim'],1,places=6); self.assertEqual(same['means']['flow_error_px_per_s'],0); self.assertTrue(same['coverage_gate']); self.assertLess(delay['means']['ssim'],same['means']['ssim']); self.assertGreater(still['means']['flow_error_px_per_s'],0); self.assertTrue(clipped['duration_mismatch']); self.assertFalse(clipped['coverage_gate']); self.assertTrue((p/'delay/worst-frames.jpg').is_file())
            print('METRICS',json.dumps({k:{'ssim':v['means']['ssim'],'flow_error':v['means']['flow_error_px_per_s'],'coverage_gate':v['coverage_gate']} for k,v in [('identical',same),('delayed',delay),('static',still),('truncated',clipped)]}))
    def test_holdout_rejection(self):
        s={'scenes':[{'draw':'points','count':1000,'gain':1.0}]}; g=lambda x:x['scenes'][0]['gain']; out,r=optimize(s,lambda x:(g(x)-2)**2,lambda x:(g(x)-1)**2)
        self.assertFalse(r['accepted']); self.assertEqual(out,s)
    def test_holdout_acceptance(self):
        s={'scenes':[{'draw':'points','count':1000,'gain':1.0}]}; g=lambda x:x['scenes'][0]['gain']; out,r=optimize(s,lambda x:(g(x)-2)**2,lambda x:(g(x)-2)**2)
        self.assertTrue(r['accepted']); self.assertGreater(g(out),1); self.assertEqual(g(s),1)
    def test_calibration_adapter_with_synthetic_renderer(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); r=p/'ref.mp4'; writer=cv2.VideoWriter(str(r),cv2.VideoWriter_fourcc(*'mp4v'),10,(160,96))
            for i in range(30):
                f=np.zeros((96,160,3),np.uint8); cv2.rectangle(f,(20+i,20),(60+i,60),(150,150,150),-1); writer.write(f)
            writer.release(); spec=p/'spec.json'; spec.write_text(json.dumps({'scenes':[{'id':'a','start':0,'end':3,'draw':'points','count':1000,'gain':1.0}]})); original=spec.read_bytes()
            class StubRedraw:
                def __init__(self,path): self.g=json.loads(path.read_text())['scenes'][0]['gain']
                def frame(self,t):
                    i=round(t*10); f=np.zeros((96,160,3),np.uint8); v=min(255,round(100*self.g)); cv2.rectangle(f,(20+i,20),(60+i,60),(v,v,v),-1); return f
            q=calibrate(r,spec,2,StubRedraw); self.assertTrue(q['accepted']); self.assertLess(q['holdout_after_trial'],q['holdout_before']); self.assertEqual(original,spec.read_bytes()); self.assertTrue((p/'spec.calibrated.json').exists()); print('CALIBRATION',json.dumps(q))
    def test_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): compare('missing','missing',d,hz=0)
if __name__=='__main__': unittest.main()
