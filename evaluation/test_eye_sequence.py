"""Test crop geometry, causal event boundaries and end-to-end miss accounting."""

import io
import json
import struct
import sys
import unittest
import zipfile
import tempfile
import hashlib
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'agent'))
from eye_sequence import AppearanceBlink,ear_from_points,eye_crop,CornerStabilizer
from fetch_mpeblink import central_entries
from rgb_protocol import registered_ids,require_frozen
from score_rgb_sequence import box_iou,match,predict,reference_events


def landmarks():
    p=np.zeros((98,2))
    for i,xy in {60:(60,80),61:(65,76),63:(75,76),64:(80,80),65:(75,84),67:(65,84),
                 68:(120,80),69:(125,76),71:(135,76),72:(140,80),73:(135,84),75:(125,84)}.items():p[i]=xy
    return p


class SequenceTests(unittest.TestCase):
    def test_confirmed_blink_has_open_closed_reopen(self):
        p=AppearanceBlink(.5,.04)
        rows=[p.update(i,i*.04,value) for i,value in enumerate([.1,.8,.9,.1])]
        self.assertEqual(rows[-1]['blink_count'],1)
        np.testing.assert_allclose(rows[-1]['blink_event'],[.04,.12,1,3])

    def test_initial_closed_segment_is_not_complete_blink(self):
        p=AppearanceBlink(.5,.04)
        rows=[p.update(i,i*.04,v) for i,v in enumerate([.9,.9,.1])]
        self.assertEqual(rows[-1]['blink_count'],0)

    def test_missing_frame_interrupts_candidate(self):
        p=AppearanceBlink(.5,.04)
        rows=[p.update(i,i*.04,v) for i,v in enumerate([.1,.9,None,.1])]
        self.assertEqual(rows[-1]['blink_count'],0)
        self.assertEqual(rows[2]['eye_state'],'unknown')

    def test_long_closure_does_not_become_short_blink(self):
        p=AppearanceBlink(.5,.04)
        values=[.1]+[.9]*30+[.1]
        rows=[p.update(i,i*.04,v) for i,v in enumerate(values)]
        self.assertEqual(rows[-1]['blink_count'],0)

    def test_hysteresis_deadband_does_not_prematurely_reopen(self):
        p=AppearanceBlink(.5,.04)
        rows=[p.update(i,i*.04,v) for i,v in enumerate([.1,.8,.45,.1])]
        self.assertIsNone(rows[2]['blink_event'])
        self.assertEqual(rows[-1]['blink_count'],1)

    def test_timestamp_gap_does_not_bridge_a_blink(self):
        p=AppearanceBlink(.5,.04)
        p.update(0,0.,.1);p.update(1,.04,.9)
        self.assertEqual(p.update(2,1.,.1)['blink_count'],0)
        with self.assertRaises(ValueError):p.update(3,1.,.1)

    def test_ear_index_pairs_match_documented_geometry(self):
        self.assertAlmostEqual(ear_from_points(landmarks()),.4)

    def test_crops_center_on_corner_midpoint(self):
        image=np.zeros((200,200,3),np.uint8);image[:,:,0]=np.arange(200,dtype=np.uint8)[None,:]
        crop,reason=eye_crop(image,landmarks(),[20,20,180,180],0,2.,.6,True)
        self.assertEqual(reason,'valid');self.assertEqual(crop.shape,(32,32,3))
        self.assertAlmostEqual(float(crop[16,16,0]),70,delta=2)

    def test_bad_eye_span_and_outside_crop_are_unknown(self):
        image=np.zeros((200,200,3),np.uint8);p=landmarks();p[64]=p[60]
        self.assertEqual(eye_crop(image,p,[0,0,200,200],0,2.,1.,True)[1],'eye_span_below_4px')
        p=landmarks();p[:,0]-=60
        self.assertEqual(eye_crop(image,p,[0,0,200,200],0,2.,1.,True)[1],'crop_outside_frame')

    def test_wrong_person_cannot_match_temporally_coincident_blink(self):
        result=match([[0.,.2,0,5]],[[0.,.2,0,5]],[0.]*6,.1)
        self.assertEqual((result['tp'],result['fp'],result['fn']),(0,1,1))
        self.assertEqual(result['missed_with_no_matching_face'],1)

    def test_matching_maximizes_cardinality(self):
        result=match([[.5,2.5,0,2],[.2,.8,1,2]],[[0,1,0,1],[2,3,2,3]],[1.]*4,.1)
        self.assertEqual((result['tp'],result['fp'],result['fn']),(2,0,0))

    def test_one_invalid_eye_does_not_silently_fuse_the_other(self):
        rows=[dict(frame=i,timestamp_s=i*.04,ear=.3,face_box=[0,0,20,20],face_count=1) for i in range(4)]
        data={'rows':rows,'probabilities':{'a0_w1.5_h1_pixels':np.array([[.1,.1],[.9,.9],[np.nan,.9],[.1,.1]])}}
        config=dict(crop=dict(aligned=False,width_factor=1.5,aspect=1.),family='pixels',fusion='mean',close_threshold=.5,min_close_s=.04)
        output=predict(data,config)
        self.assertEqual(output[2]['eye_state'],'unknown');self.assertEqual(output[-1]['blink_count'],0)

    def test_sparse_zip_directory_parser(self):
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED) as archive:archive.writestr('train/1/annotation.json',b'{"length":3}')
        raw=buffer.getvalue();index=raw.rfind(b'PK\x05\x06');fields=struct.unpack_from('<4s4H2IH',raw,index)
        entries=central_entries(raw[fields[-2]:fields[-2]+fields[-3]])
        self.assertEqual(entries[0]['name'],'train/1/annotation.json');self.assertEqual(entries[0]['size'],12)
        self.assertEqual(entries[0]['offset'],0)

    def test_supplement_uses_first_registered_glasses_matches(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp);protocol={'holdout':{'video_ids':[1]},'holdout_eyewear_supplement':{'ordered_candidate_ids':[2,3,4,5],'target_clear_glasses_clips':2}}
            audit={'2':{'glasses':'no'},'3':{'glasses':'yes'},'4':{'glasses':'yes'},'5':{'glasses':'yes'}}
            (work/'test_supplement_eyewear_eligibility.json').write_text(json.dumps(audit))
            self.assertEqual(registered_ids(protocol,work,'test'),[1,3,4])

    def test_supplement_cannot_skip_a_registered_candidate(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp);protocol={'holdout':{'video_ids':[1]},'holdout_eyewear_supplement':{'ordered_candidate_ids':[2,3,4],'target_clear_glasses_clips':1}}
            (work/'test_supplement_eyewear_eligibility.json').write_text(json.dumps({'3':{'glasses':'yes'}}))
            with self.assertRaises(ValueError):registered_ids(protocol,work,'test')

    def test_no_detection_stays_in_blink_denominator(self):
        result=match([],[[0.,.2,0,5]],[0.]*6,.1,valid_eyes=[False]*6)
        self.assertEqual(result['fn'],1)
        self.assertEqual(result['truth_blinks'],1)
        self.assertEqual(result['missed_with_geometry_valid_target_eye_pair'],0)

    def test_exact_temporal_iou_cutoff_is_stable_to_roundoff(self):
        result=match([[.08,.12,2,3]],[[0.,.4,0,10]],[1.]*11,.1)
        self.assertEqual(result['tp'],1)

    def test_freeze_rejects_protocol_and_code_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'evaluation/results/rgb_sequence').mkdir(parents=True)
            protocol=root/'evaluation/rgb_sequence_protocol.json';protocol.write_text('{}')
            code=root/'module.py';code.write_text('value=1')
            sha=lambda p:hashlib.sha256(p.read_text(encoding='utf-8').encode()).hexdigest()
            frozen={'protocol_sha256':sha(protocol),'code_sha256':{'module.py':sha(code)}}
            (root/'evaluation/results/rgb_sequence/frozen.json').write_text(json.dumps(frozen))
            self.assertEqual(require_frozen(root),frozen)
            protocol.write_text('{"changed":true}')
            with self.assertRaises(ValueError):require_frozen(root)
            protocol.write_text('{}');code.write_text('value=2')
            with self.assertRaises(ValueError):require_frozen(root)

    def test_invalid_publisher_interval_is_counted_not_guessed(self):
        truth,boundary,invalid=reference_events([[1,2,0],[3321,323,0],[0,1,0],[8,9,0]],25.,10)
        self.assertEqual(invalid,1);self.assertEqual(boundary,2)
        self.assertEqual(len(truth),1)
        np.testing.assert_allclose(truth[0],[.04,.12,1,3])

    def test_corner_filter_is_causal_and_translates_with_face(self):
        p=landmarks();box=np.array([20.,20.,180.,180.]);f=CornerStabilizer(.08)
        first=f.update(p,box,0.).copy()
        shifted=p+np.array([10.,0.]);second=f.update(shifted,box+np.array([10.,0.,10.,0.]),.04)
        np.testing.assert_allclose(second[[60,64,68,72]],p[[60,64,68,72]]+[10.,0.])
        f.update(shifted+20,box,.08)
        np.testing.assert_array_equal(first,p)

    def test_corner_filter_resets_on_missing_or_face_jump(self):
        p=landmarks();f=CornerStabilizer(.08);f.update(p,[20,20,180,180],0.)
        self.assertIsNone(f.update(None,None,.04))
        moved=p+[300.,0.];box=[320,20,480,180]
        np.testing.assert_allclose(f.update(moved,box,.08),moved)
        jumped=p+[600.,0.];box2=[620,20,780,180]
        np.testing.assert_allclose(f.update(jumped,box2,.12),jumped)

    def test_raw_corner_ablation_does_not_change_points(self):
        p=landmarks();np.testing.assert_array_equal(CornerStabilizer(0).update(p,[20,20,180,180],0.),p)

    def test_box_overlap_units_are_xyxy(self):
        self.assertAlmostEqual(box_iou([0,0,10,10],[5,0,15,10]),1/3)


if __name__=='__main__':unittest.main()
