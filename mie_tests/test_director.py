import copy, unittest, tempfile, json
from pathlib import Path
import numpy as np
from rea_upgrade.director import compile_director, normalize_upstream, validate, model_packet
from rea_upgrade.render_director import render_at, validate_layout
from rea_upgrade.director_proof import fresh, file_hash
from rea_upgrade.director import digest
from rea_upgrade.demo_director import brief, REMIX

def evidence(audio=True):
    return {'schema':'motion-ir/evidence-0.2','source':{'duration':10},'clock':{'hz':10},'coverage':{'complete':True},'observations':[{'id':f'f{i}','t':i/10,'change':.001} for i in range(100)],'assets':[{'id':f'f{i}','t':i/10,'sha256':'a'*64} for i in range(0,100,10)],'audio':{'status':'measured' if audio else 'absent','events':[{'t':2.08},{'t':4.71},{'t':7.38}] if audio else []}}
class DirectorTests(unittest.TestCase):
    def test_cue_anchors_and_carry(self):
        ir=compile_director(evidence(),brief());self.assertEqual([b['start'] for b in ir['beats']],[0,2.08,4.71,7.38]);self.assertTrue(validate(ir));self.assertTrue(all(b['continuity']['status']=='design_choice_not_recovered_causality' for b in ir['beats'][1:]))
    def test_missing_audio_and_invalid(self):
        ev=evidence(False);ir=compile_director(ev,brief());self.assertEqual(ir['beats'][1]['anchor']['kind'],'manual_unconfirmed');ev['coverage']['complete']=False
        with self.assertRaises(ValueError):compile_director(ev,brief())
    def test_upstream_adapter(self):
        b={'shots':[{'id':'s1','start':0,'end':10,'text':[{'text':'example'}],'layers':{},'vlm':{'answer':'unverified'},'camera_path':{'segments':[]}}],'audio':{'status':'provided'},'speech':[]};ir=compile_director(evidence(),brief(),b);self.assertEqual(ir['beats'][2]['upstream_shot_ids'],['s1']);self.assertEqual(ir['upstream']['shots'][0]['status'],'upstream_report_not_independently_verified')
    def test_seek_remix_and_holds(self):
        ir=compile_director(evidence(),brief());a=np.array(render_at(ir,6));render_at(ir,9);self.assertTrue(np.array_equal(a,np.array(render_at(ir,6))));self.assertTrue(np.array_equal(np.array(render_at(ir,9.1)),np.array(render_at(ir,9.8))));alt=copy.deepcopy(ir);alt['theme']=copy.deepcopy(REMIX);validate(alt);self.assertFalse(np.array_equal(a,np.array(render_at(alt,6))))
    def test_packet_no_calls_and_invalid_recipe(self):
        ir=compile_director(evidence(),brief());self.assertEqual(model_packet(ir,'video')['status'],'not_dispatched');b=brief();b['beats'][1]['job']='unknown'
        with self.assertRaises(ValueError):compile_director(evidence(),b)

    def test_layout_and_stale_proof(self):
        ir=compile_director(evidence(),brief());self.assertTrue(validate_layout(ir));alt=copy.deepcopy(ir);alt['theme']['metric']='888888888888'
        with self.assertRaises(ValueError):validate_layout(alt)
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'fixture';f.write_bytes(b'test');p={'ir_sha256':digest(ir),'video_sha256':file_hash(f)};self.assertTrue(fresh(p,ir,f));self.assertFalse(fresh(p,alt,f));f.write_bytes(b'changed');self.assertFalse(fresh(p,ir,f))
    def test_trial_protocol_integrity(self):
        from rea_upgrade.trial_protocol import prepare
        from rea_upgrade.director import dump
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'evidence').mkdir();f=p/'evidence'/'frame.jpg';f.write_bytes(b'fixture');ev=evidence()
            for a in ev['assets']:a.update(path='frame.jpg',sha256=hashlib.sha256(b'fixture').hexdigest())
            dump(p/'evidence'/'motion-ir.json',ev);dump(p/'brief.json',brief());dump(p/'director.json',compile_director(ev,brief()));r=prepare(p);self.assertEqual(r['status'],'not_run');self.assertEqual([a['id'] for a in r['arms']],['A','B','C']);f.write_bytes(b'tampered')
            with self.assertRaises(ValueError):prepare(p)
