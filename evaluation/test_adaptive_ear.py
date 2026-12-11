"""Verify causal adaptation and closure behavior before the new holdout."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'agent'))
from adaptive_ear import AdaptiveEar
from ear_calibration import EarCalibration

P = dict(prefix_s=10.,quantile=.9,baseline_min_samples=30,median_window_s=0.,ratio=.95,history_s=2.,baseline_mode='rolling_open')


def row(i,ear=.3):
    return dict(frame=i,timestamp_s=i/30,ear=ear,eye_state='open',blink_count=0,head_move=1.)


class AdaptiveTests(unittest.TestCase):
    def warm(self,policy):
        for i in range(301):policy.update(row(i))

    def test_fixed_mode_preserves_previous_classifier(self):
        p={**P,'baseline_mode':'frozen'}
        a,b=AdaptiveEar(p),EarCalibration(p)
        for i in range(350):
            x,y=a.update(row(i,.25 if 310<=i<315 else .3)),b.update(row(i,.25 if 310<=i<315 else .3))
            for key in y:self.assertEqual(x[key],y[key])

    def test_current_sample_does_not_enter_own_baseline(self):
        a=AdaptiveEar(P);self.warm(a)
        result=a.update(row(301,.6))
        self.assertAlmostEqual(result['ear_baseline'],.3)

    def test_closure_cannot_drag_baseline_down(self):
        a=AdaptiveEar(P);self.warm(a)
        for i in range(301,500):
            r=a.update(row(i,.2))
            self.assertEqual(r['eye_state'],'closed')
            self.assertAlmostEqual(r['ear_baseline'],.3)

    def test_missing_samples_do_not_enter_open_history(self):
        a=AdaptiveEar(P);self.warm(a)
        a.update(row(301,None))
        self.assertTrue(all(v is not None for _,v in a.open_history))

    def test_slow_open_drift_can_raise_baseline(self):
        a=AdaptiveEar(P);self.warm(a)
        for i in range(301,600):r=a.update(row(i,.3+(i-300)*.0001))
        self.assertGreater(r['ear_baseline'],.32)

    def test_gap_breaks_blink_counter(self):
        a=AdaptiveEar(P);self.warm(a)
        a.update(row(301,.2))
        r=a.update(row(400))
        self.assertEqual(r['blink_count'],0)


if __name__=='__main__':unittest.main()
