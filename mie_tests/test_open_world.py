import copy
from pathlib import Path
import tempfile
import unittest
import cv2
import numpy as np
from rea_upgrade.open_world import discover, wave, link_reports, model_packet
from rea_upgrade.director import digest
from rea_upgrade.render_wave import render_at, render, compare_foreground


def fixture(omega=.8, duplicate=False, mono=False):
    ims=[]
    x=np.arange(18,222); u=(x-x[0])/(x[-1]-x[0])
    for i in range(24):
        im=np.full((160,240,3),255,np.uint8)
        y=wave([80,36,6.1,omega,.2],u,i/12)
        col=(30,30,30) if mono else (180,75,20)
        cv2.polylines(im,[np.column_stack([x,y]).astype(np.int32)],False,col,2,cv2.LINE_AA)
        if duplicate: cv2.polylines(im,[np.column_stack([x,y+20]).astype(np.int32)],False,col,2,cv2.LINE_AA)
        ims.append(im)
    return ims


class OpenWorldTests(unittest.TestCase):
    def test_wave_heldout(self):
        r=discover(fixture(),12)
        self.assertEqual(r['status'],'candidate'); self.assertLess(r['metrics']['heldout_curve_rmse_px'],1.8)
        self.assertAlmostEqual(r['parameters']['radians_per_second'],.8,delta=.08)
        self.assertEqual(set(r['evidence_frames']['fit'])&set(r['evidence_frames']['holdout']),set())
    def test_static_rejection(self):
        self.assertEqual(discover(fixture(omega=0),12)['status'],'unknown')
    def test_multi_curve_rejection(self):
        self.assertEqual(discover(fixture(duplicate=True),12)['status'],'unknown')
    def test_unseen_chroma_rejection(self):
        r=discover(fixture(mono=True),12); self.assertEqual(r['status'],'unknown')
        with self.assertRaises(ValueError): render_at(r,0)
    def test_deterministic_and_editable(self):
        r=discover(fixture(),12); a=render_at(r,.8); render_at(r,0)
        self.assertTrue(np.array_equal(a,render_at(r,.8)))
        b=copy.deepcopy(r); b['parameters']['amplitude_px']*=.5
        self.assertFalse(np.array_equal(a,render_at(b,.8)))
        self.assertFalse(np.array_equal(a,render_at(r,.8,'signal')))
    def test_encoded_compare(self):
        r=discover(fixture(),12)
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a.mp4'; b=Path(d)/'b.mp4'; render(r,a); render(r,b)
            m=compare_foreground(a,b,r); self.assertEqual(m['frames'],24); self.assertAlmostEqual(m['foreground_iou'],1)

    def test_stage_link_and_reject_mismatch(self):
        stage={'schema':'mie.motion-ir/0.5','source_sha256':'a','status':'review_required','objects':[]}
        upstream={'source':{'sha256_head':'a'},'shots':[]}
        up,links=link_reports('a','b',upstream,[stage]); self.assertEqual(up['status'],'supplied'); self.assertTrue(links[0]['context_only'])
        with self.assertRaises(ValueError): link_reports('c','b',upstream,[stage])
        with self.assertRaises(ValueError): link_reports('c','b',None,[stage])
        with self.assertRaises(ValueError): link_reports('a','b',None,[{'schema':'director-ir/0.6','source_evidence_sha256':'c'}])
    def test_packet_bound_to_evidence(self):
        ev={'assets':[{'id':'f0','path':'frame.jpg','sha256':'abc'}]}; route={'evidence_sha256':digest(ev),'source_sha256':'d','status':'unknown'}
        self.assertEqual(model_packet(route,ev,'images')['status'],'not_dispatched')
        with self.assertRaises(ValueError): model_packet(route,{'assets':[]},'images')
