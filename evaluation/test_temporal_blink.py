"""Temporal blink counter regressions; closure state must remain unchanged."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'agent'))
from temporal_blink import TemporalBlink
from ear_calibration import EarCalibration
from optimize_recall import score_policy
from calibrate_ear import score

CLOSURE = dict(prefix_s=10.,quantile=.9,baseline_min_samples=30,median_window_s=.08,ratio=.89)
P = dict(policy_family='temporal_blink',closure_parameters=CLOSURE,history_s=2.,blink_quantile=.5,
         blink_median_s=0.,blink_ratio=.96,min_blink_s=.08,max_blink_s=.6)


def row(i,ear=.3,ts=None):
    return dict(frame=i,timestamp_s=i/30 if ts is None else ts,ear=ear,head_move=1.,eye_state='open',blink_count=0)


class TemporalTests(unittest.TestCase):
    def warm(self,p):
        for i in range(301):p.update(row(i))

    def test_shallow_dip_can_count_without_changing_eye_closure(self):
        p=TemporalBlink(P);self.warm(p)
        for i in range(301,305):self.assertEqual(p.update(row(i,.28))['eye_state'],'open')
        r=p.update(row(305))
        self.assertEqual(r['blink_count'],1)
        self.assertEqual(r['eye_state'],'open')
        self.assertEqual(r['blink_event'][2:], [301,305])

    def test_one_sample_spike_does_not_count(self):
        p=TemporalBlink(P);self.warm(p)
        p.update(row(301,.28))
        self.assertIsNone(p.update(row(302))['blink_event'])
        self.assertEqual(p.blink_count,0)

    def test_sustained_closure_is_not_relabelled_as_open_eye(self):
        p=TemporalBlink(P);self.warm(p)
        for i in range(301,500):
            r=p.update(row(i,.2))
            if i>303:self.assertEqual(r['eye_state'],'closed')
            self.assertEqual(r['blink_count'],0)

    def test_gap_interrupts_candidate(self):
        p=TemporalBlink(P);self.warm(p)
        p.update(row(301,.28))
        self.assertIsNone(p.update(row(305,ts=12.))['blink_event'])
        self.assertEqual(p.blink_count,0)

    def test_missing_measurement_interrupts_candidate(self):
        p=TemporalBlink(P);self.warm(p)
        p.update(row(301,.28));p.update(row(302,None))
        for i in range(303,310):p.update(row(i))
        self.assertEqual(p.blink_count,0)

    def test_old_eye_state_identical_for_every_frame(self):
        p,old=TemporalBlink(P),EarCalibration(CLOSURE)
        for i in range(450):
            x=row(i,.22 if 320<=i<325 else .28 if 350<=i<360 else .3)
            actual,expected=p.update(x),old.update(x)
            for key in ['eye_state','ear_filtered','ear_baseline','ear_threshold','calibration_state']:
                self.assertEqual(actual[key],expected[key])

    def test_current_spike_cannot_inflate_own_reference(self):
        p=TemporalBlink(P);self.warm(p)
        r=p.update(row(301,.6))
        self.assertAlmostEqual(r['blink_baseline'],.3)

    def test_event_scorer_does_not_exclude_undetected_truth(self):
        rows=[];tags=[]
        p=TemporalBlink(P)
        for i in range(330):
            rows.append(p.update(row(i)))
            tags.append([str(i),'1' if 310<=i<315 else '-1','X','C' if 310<=i<315 else 'X','X','C' if 310<=i<315 else 'X','X']+['0']*12)
        temporal=score_policy(rows,tags,10.)
        baseline=score(rows,tags,10.)
        self.assertEqual(temporal['blink_events']['truth_complete'],baseline['blink_events']['truth_complete'])
        self.assertEqual(temporal['blink_events']['fn'],1)
        self.assertEqual(temporal['frame_fully_closed'],baseline['frame_fully_closed'])


if __name__=='__main__':unittest.main()
