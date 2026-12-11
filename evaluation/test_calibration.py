"""Regression checks for frozen, causal session calibration and scoring."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agent'))
from ear_calibration import EarCalibration, quantile
from calibrate_ear import score

PARAMETERS = dict(prefix_s=10., baseline_min_samples=30, quantile=.9, ratio=.9)


def row(i, ear=.3, ts=None):
    return dict(frame=i, timestamp_s=i/5 if ts is None else ts, ear=ear,
                eye_state='closed', blink_count=99, head_move=1., face_box=[0,0,10,10])


class CalibrationTests(unittest.TestCase):
    def test_no_lookahead_and_no_warmup_labels(self):
        policy = EarCalibration(PARAMETERS)
        for i in range(50):
            self.assertEqual(policy.update(row(i))['eye_state'], 'unknown')
        result = policy.update(row(50))
        self.assertEqual(result['eye_state'], 'open')
        self.assertAlmostEqual(result['ear_threshold'], .27)

    def test_frozen_after_warmup(self):
        policy = EarCalibration(PARAMETERS)
        for i in range(51):
            policy.update(row(i))
        later = policy.update(row(51, .6))
        self.assertAlmostEqual(later['ear_baseline'], .3)

    def test_scale_invariance(self):
        a, b = EarCalibration(PARAMETERS), EarCalibration(PARAMETERS)
        for i in range(60):
            ear = .3 if i < 55 else .24
            self.assertEqual(a.update(row(i, ear))['eye_state'], b.update(row(i, ear*.7))['eye_state'])

    def test_insufficient_calibration_abstains(self):
        policy = EarCalibration(PARAMETERS)
        policy.update(row(0))
        self.assertEqual(policy.update(row(50))['calibration_state'], 'unavailable')

    def test_gap_never_completes_blink(self):
        policy = EarCalibration(PARAMETERS)
        for i in range(51):
            policy.update(row(i))
        policy.update(row(51, .2))
        self.assertEqual(policy.update(row(52, ts=12.))['blink_count'], 0)

    def test_complete_blink_counts_once(self):
        policy = EarCalibration(PARAMETERS)
        for i in range(51):
            policy.update(row(i))
        policy.update(row(51, .2))
        self.assertEqual(policy.update(row(52))['blink_count'], 1)

    def test_missing_ear_is_unknown(self):
        policy = EarCalibration(PARAMETERS)
        for i in range(51):
            policy.update(row(i))
        self.assertEqual(policy.update(row(51, None))['eye_state'], 'unknown')

    def test_strict_time_order(self):
        policy = EarCalibration(PARAMETERS)
        policy.update(row(0))
        with self.assertRaises(ValueError):
            policy.update(row(0))

    def test_quantile_interpolation(self):
        self.assertAlmostEqual(quantile([.1, .2, .3], .9), .28)

    def test_gap_runs_excluded_from_blink_metrics(self):
        rows = [dict(row(i, ts=t), eye_state=e) for i,(t,e) in enumerate([(10.,'open'),(10.1,'closed'),(11.,'open')])]
        tags = [['0','-1','X','X','X','X','X']+['0']*12 for _ in rows]
        self.assertEqual(score(rows,tags,10.)['blink_events']['predicted_complete'], 0)

    def test_missing_annotations_are_not_negatives(self):
        rows = [dict(row(i,ts=10.+i/10),eye_state=e) for i,e in enumerate(['open','closed','open'])]
        tags = [None]*3
        result = score(rows,tags,10.)
        self.assertEqual(result['evaluated_visible_frames'], 0)
        self.assertEqual(result['blink_events']['fp'], 0)

    def test_causal_median_rejects_one_sample_spike_at_native_rate(self):
        policy = EarCalibration({**PARAMETERS,'median_window_s':.08})
        for i in range(301):
            policy.update(row(i,ts=i/30))
        result = policy.update(row(301,.2,ts=301/30))
        self.assertEqual(result['eye_state'],'open')
        self.assertAlmostEqual(result['ear_filtered'], .3)


if __name__ == '__main__':
    unittest.main()
