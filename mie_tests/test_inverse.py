import json, math, tempfile, unittest
from pathlib import Path
import cv2, numpy as np
from rea_upgrade.inverse import invert, export, curve, fit_channel, detect
from rea_upgrade.render_vector import frame_at, render
from rea_upgrade.metrics import frames, spatial


def fixture(path, duplicate=False, variant=0):
    # Independently authored oracle: not the fitter's curve() or generated renderer.
    n=72; W,H=320,200; fps=24
    out=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),fps,(W,H)); assert out.isOpened()
    u=np.linspace(0,1,20001); x=3*(1-u)**2*u*.18+3*(1-u)*u*u*.42+u**3; y=3*(1-u)**2*u*.03+3*(1-u)*u*u*.96+u**3
    truth=[]
    for i in range(n):
        t=i/(n-1); k=1-math.exp(-(4.3+variant)*t)*(math.cos(11.7*t)+(4.3+variant)/11.7*math.sin(11.7*t))
        a=(45+180*np.interp(t,x,y),53+22*k,40+13*t,19+3*t,-30+78*t); b=(252-65*t,145-10*t,34,16,20-44*t)
        im=np.full((H,W,3),(19,22,25),np.uint8)
        for j,(r,color) in enumerate(((a,(220,145,36)),(b,(45,185,230)))):
            if j==0 and 25<=i<33: continue
            cx,cy,w,h,angle=r; pts=cv2.boxPoints(((float(cx),float(cy)),(float(w),float(h)),float(angle)));cv2.fillConvexPoly(im,np.rint(pts).astype('int32'),color)
        if duplicate: cv2.rectangle(im,(12,110),(55,132),(220,145,36),-1)
        cv2.circle(im,(300,180),2,(80,210,85),-1);out.write(im);truth.append([a,b])
    out.release();return np.array(truth)


class TestInverse(unittest.TestCase):
    def test_mechanisms(self):
        t=np.linspace(0,1,70);y=18+65*(1-np.exp(-4.1*t)*(np.cos(12.2*t)+4.1/12.2*np.sin(12.2*t)))
        f=fit_channel(t,y);self.assertEqual(f['kind'],'spring');self.assertLess(f['test_rmse'],.02); self.assertAlmostEqual(f['params'][2],4.1,places=2)
        self.assertEqual(fit_channel(t,np.ones_like(t)*3)['kind'],'constant')
    def test_blind_video(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); truth=fixture(p/'r.mp4',variant=.7); ir=invert(p/'r.mp4'); self.assertEqual(ir['status'],'candidate',[(o['status'],o['missing']) for o in ir['objects']]); self.assertEqual(len(ir['objects']),2)
            a=min(ir['objects'],key=lambda o:o['observations'][0][1]); self.assertEqual(a['visible_frame_runs'],[[0,25],[33,72]])
            obs=np.array(a['observations']);self.assertLess(np.sqrt(np.mean((obs[:,1:3]-truth[obs[:,0].astype(int),0,:2])**2)),1.5)
            self.assertEqual(a['channels']['y']['kind'],'spring');self.assertTrue(export(ir,p/'out'));self.assertNotIn('.mp4',(p/'out/animation.html').read_text()); self.assertTrue((p/'out/animation.json').exists())
            spec=json.loads((p/'out/animation.json').read_text());first=frame_at(spec,1.0);frame_at(spec,2.5);self.assertTrue(np.array_equal(first,frame_at(spec,1.0)))
            render(p/'out',p/'candidate.mp4');pairs=list(zip(frames(p/'r.mp4',320,200,24,72,True),frames(p/'candidate.mp4',320,200,24,72,True)));self.assertEqual(len(pairs),72);self.assertGreater(np.mean([spatial(a,b)['ssim'] for a,b in pairs]),.95)
    def test_same_hue_abstention(self):
        im=np.zeros((120,160,3),np.uint8);cv2.rectangle(im,(10,20),(55,45),(220,145,36),-1);cv2.rectangle(im,(90,70),(135,95),(220,145,36),-1)
        hue=int(cv2.cvtColor(im,cv2.COLOR_BGR2HSV)[30,30,0]);v,reason=detect(im,hue);self.assertIsNone(v);self.assertEqual(reason,'ambiguous_multiple_same_hue')
    def test_square_abstention(self):
        im=np.zeros((100,100,3),np.uint8);cv2.rectangle(im,(25,25),(65,65),(220,145,36),-1);hue=int(cv2.cvtColor(im,cv2.COLOR_BGR2HSV)[35,35,0]);self.assertEqual(detect(im,hue)[1],'orientation_ambiguous')

if __name__=='__main__': unittest.main()
