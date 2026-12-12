"""Offline tests. Run via python -m unittest discover -s experiments/phase_lock -v."""
import json
import math
from pathlib import Path
import tempfile
import unittest

import cv2 as cv
import numpy as np

import feedback
import garden
import observe

ROOT = Path(__file__).resolve().parent


class ProbeTests(unittest.TestCase):
    def test_equal_budget_and_subset(self):
        for start in range(18):
            initial = {(start + i*18)%72 for i in range(4)}
            plans = observe.schedules(start,36.001)
            for plan in plans.values():
                self.assertEqual(len(plan),8)
                self.assertEqual(len(set(plan)),8)
                self.assertTrue(initial <= set(plan))
                self.assertTrue(set(plan) <= set(range(72)))

    def test_no_undeclared_pose_queries(self):
        accesses=[]
        def read(i):
            accesses.append(i)
            return -332*np.exp(-2j*np.pi*i/72),0
        plans, trajectories, centre, ratio = observe.trial(read,5)
        self.assertEqual(set(accesses),set().union(*plans.values()))
        self.assertAlmostEqual(centre,36)
        self.assertEqual(trajectories['contact'][-1],0)  # no forced turn
        self.assertGreater(trajectories['geometry4'][-1],89)

    def test_pin_prior_rejects_stationary_driver(self):
        with self.assertRaisesRegex(ValueError,'driver'):
            observe.closest([1+0j]*4,[0,18,36,54])

    def test_digest_failure(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'unknown.webm'
            path.write_bytes(b'not source')
            with self.assertRaisesRegex(ValueError,'digest'):
                observe.check_hash(path,observe.WEBM)

    def test_refuse_contradicted_prior(self):
        with self.assertRaisesRegex(ValueError,'contradicted'):
            observe.compile_score({'controls':{'offsets':[
                {'geometry_probe_peak_deg':{'unchanged':2.1}}]}})


class LoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv.setNumThreads(1)
        cls.scene=garden.Scene(json.loads((ROOT/'score.json').read_text()))
        cls.d=np.array([cls.scene.time(i)*2*math.pi for i in range(360)])
        cls.q=np.array([cls.scene.orientation(i) for i in range(360)])
        cls.h=cls.scene.half

    def test_pass_and_lag_sweep(self):
        for lag in [-9,-3,0,1,6,7,11]:
            q=np.unwrap(np.angle(np.exp(1j*np.roll(self.q,lag))))
            r=feedback.diagnose(self.d,q,self.h)
            self.assertEqual(r['decision'],'retime' if lag else 'pass')
            self.assertEqual(r['detected_lag_frames'],lag)

    def test_local_slip_cannot_trigger_global_patch(self):
        q=self.q.copy()
        q[180:250]=np.roll(self.q,5)[180:250]
        self.assertEqual(feedback.diagnose(self.d,q,self.h)['decision'],'reject')

    def test_reverse_frozen_and_missing(self):
        for q in [-self.q,self.q*0,self.q[:-1],self.q*np.nan]:
            self.assertEqual(feedback.diagnose(self.d,q,self.h)['decision'],'reject')
        with self.assertRaises(ValueError):
            feedback.centroid(np.zeros((110,140),np.uint8))
        mask=np.eye(2,dtype=np.uint8).repeat(12,0).repeat(12,1)
        mask[10:14]=0
        with self.assertRaises(ValueError):
            feedback.centroid(mask)

    def test_seek_and_wrap(self):
        first=self.scene.render(0)
        self.scene.render(311)
        self.assertTrue(np.array_equal(first,self.scene.render(0)))
        self.assertTrue(np.array_equal(first,self.scene.render(self.scene.total)))
        delta=cv.absdiff(first,self.scene.render(359))[740:1150].mean()
        self.assertLess(float(delta),3.)

    def test_ruby_visibility_at_contacts_and_last_occlusion(self):
        # Missing endpoint tests use the actual frame detector, not pose arrays.
        for i in [0,51,146,224,309,311,359]:
            frame=self.scene.render(i)
            r,g,b=[q.astype(np.int16) for q in cv.split(frame)]
            p=feedback.centroid((r-g>82) & (r>125) & (b>g+12))
            self.assertLess(abs(np.linalg.norm(p-[480,865])/163-1),.05)


if __name__=='__main__':
    unittest.main()
