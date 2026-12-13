"""Regression checks for the EAR-trend + quality presentation layer (P1)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'agent'), str(ROOT / 'evaluation')]

from ear_calibration import EarCalibration
from eye_presentation import present, quality, trend_label


PARAMS = dict(prefix_s=10.0, quantile=0.9, baseline_min_samples=3, median_window_s=0.08, ratio=0.89)


class QualityTests(unittest.TestCase):
    def test_face_missing_is_unknown(self):
        self.assertEqual(quality(None, 'unknown', face_present=False), 'unknown')
        self.assertEqual(present({'ear': None, 'eye_state': 'unknown', 'face_box': None})['quality'], 'unknown')

    def test_warmup_or_unavailable_is_unknown(self):
        self.assertEqual(quality(0.31, 'unknown', calibration_state='warming_up'), 'unknown')
        self.assertEqual(quality(0.31, 'open', calibration_state='unavailable'), 'unknown')

    def test_valid_face_without_paired_crop_is_low(self):
        row = {'ear': 0.31, 'eye_state': 'unknown', 'face_box': [0, 0, 10, 10], 'eye_probabilities': [0.2, None]}
        self.assertEqual(present(row)['quality'], 'low')

    def test_single_crop_is_low_not_ok(self):
        row = {'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 10, 10], 'eye_probabilities': [0.2]}
        self.assertEqual(present(row)['quality'], 'low')

    def test_out_of_range_probability_is_low(self):
        row = {'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 10, 10], 'eye_probabilities': [-0.1, 1.1]}
        self.assertEqual(present(row)['quality'], 'low')

    def test_oversized_integer_probability_is_low(self):
        row = {'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 10, 10], 'eye_probabilities': [10 ** 400, 0.5]}
        self.assertEqual(present(row)['quality'], 'low')

    def test_explicit_null_calibration_is_unknown(self):
        row = {'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 10, 10], 'calibration_state': None}
        self.assertEqual(present(row)['quality'], 'unknown')

    def test_both_crops_valid_is_ok(self):
        row = {'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 10, 10], 'eye_probabilities': [0.2, 0.8]}
        self.assertEqual(present(row)['quality'], 'ok')

    def test_agent_row_without_crop_signal_is_ok(self):
        self.assertEqual(present({'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 10, 10]})['quality'], 'ok')

    def test_uncertain_state_with_good_signal_stays_ok(self):
        row = {'ear': 0.31, 'eye_state': 'unknown', 'face_box': [0, 0, 10, 10], 'eye_probabilities': [0.2, 0.8]}
        self.assertEqual(present(row)['quality'], 'ok')

    def test_ear_trend_prefers_smoothed_value(self):
        out = present({'ear': 0.29, 'ear_filtered': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 1, 1]})
        self.assertEqual(out['ear_trend'], 0.31)
        self.assertEqual(out['ear_state'], 'open')

    def test_malformed_smoothed_ear_falls_back_to_raw(self):
        out = present({'ear': 0.29, 'ear_filtered': 'bad', 'eye_state': 'open', 'face_box': [0, 0, 1, 1]})
        self.assertEqual(out['ear_trend'], 0.29)
        self.assertEqual(out['quality'], 'ok')

    def test_trend_label_rejects_non_numeric(self):
        self.assertEqual(trend_label('bad'), 'none')
        self.assertEqual(trend_label(None), 'none')
        self.assertEqual(trend_label(float('nan')), 'none')
        self.assertEqual(trend_label(10 ** 400), 'none')
        self.assertEqual(trend_label(0.31234), '0.3123')

    def test_oversized_smoothed_ear_falls_back_to_raw(self):
        out = present({'ear': 0.29, 'ear_filtered': 10 ** 400, 'eye_state': 'open', 'face_box': [0, 0, 1, 1]})
        self.assertEqual(out['ear_trend'], 0.29)
        self.assertEqual(out['quality'], 'ok')

    def test_blink_count_is_marked_experimental(self):
        out = present({'ear': 0.31, 'eye_state': 'open', 'face_box': [0, 0, 1, 1], 'blink_count': 2})
        self.assertTrue(out['blink_count_experimental'])
        self.assertNotIn('blink_count_experimental', present({'ear': 0.31, 'eye_state': 'open'}))

    def test_scoring_keys_are_preserved(self):
        row = {'frame': 7, 'timestamp_s': 1.4, 'face_box': [1, 2, 3, 4], 'ear': 0.31,
               'ear_filtered': 0.305, 'eye_state': 'open', 'blink_count': 2, 'head_move': 0.1,
               'eye_probabilities': [0.2, 0.8], 'calibration_state': 'ready'}
        out = present(row)
        for key, value in row.items():
            self.assertIn(key, out)
            self.assertEqual(out[key], value)
        self.assertNotEqual(out['quality'], None)


class WarmupIntegrationTests(unittest.TestCase):
    def test_calibration_warmup_then_ready(self):
        policy = EarCalibration(PARAMS)
        first = present(policy.update({'frame': 0, 'timestamp_s': 0.0, 'ear': 0.31}))
        self.assertEqual(first['calibration_state'], 'warming_up')
        self.assertEqual(first['quality'], 'unknown')
        last = first
        for i in range(1, 51):
            last = present(policy.update({'frame': i, 'timestamp_s': i * 0.2, 'ear': 0.31}))
        # 50 frames at 0.2 s reach t=10.0 s: the 10 s prefix closes and a baseline is fit.
        self.assertEqual(last['calibration_state'], 'ready')
        self.assertEqual(last['quality'], 'ok')


if __name__ == '__main__':
    unittest.main()
