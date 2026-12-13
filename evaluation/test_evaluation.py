"""Regression checks for sparse blink windows and event evaluation."""

import sys
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "agent"), str(ROOT / "evaluation")]

from dms_agent import BLINK_WINDOW_S, Frame, PerceptionWindow, read_frames
from driver_profile import fit_profile, generate_history
from evaluate_scenarios import CONTEXTS, evaluate, synthetic_frames
from evaluate_independent import match_events


class EvaluationRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = ROOT / "agent/demo_events.jsonl"
        cls.profile = fit_profile(generate_history(),
                                  [f.ear for f in read_frames(source) if f.eye == "open"], source)
        cls.context, cls.driven = CONTEXTS["night_highway_hot_100"]

    def test_four_second_zero_blink_regression(self):
        frames = synthetic_frames("four_second_gap_then_regular")
        old = evaluate(frames, self.profile, self.context, self.driven, "personal_4s")
        corrected = evaluate(frames, self.profile, self.context, self.driven, "personal_30s")
        self.assertEqual(old["first_preventive_s"], 4.0)
        self.assertIsNone(corrected["first_preventive_s"])
        self.assertEqual(BLINK_WINDOW_S, 30)

    def test_fast_blinks_are_one_sample_each(self):
        result = evaluate(synthetic_frames("fast_blinks"), self.profile, self.context, self.driven, "personal_30s")
        self.assertIsNone(result["first_sustained_closure_s"])
        self.assertEqual(result["first_preventive_s"], 30.0)

    def test_sustained_closure_gate_survives_warmup(self):
        frame = lambda i: Frame(i, i / 5, "closed", 0.27, 0, 1.0)
        window = PerceptionWindow()
        for i in range(3):
            risk = window.update(frame(i), self.profile, self.context, self.driven)
        self.assertGreaterEqual(window.closed_s + 1e-9, 0.4)
        self.assertIsNone(risk.blink_bpm)

    def test_gap_discards_rate_observation(self):
        window = PerceptionWindow()
        for i in range(160):
            window.update(Frame(i, i / 5, "open", 0.31, 0, 1), self.profile, self.context, self.driven)
        risk = window.update(Frame(160, 40.0, "open", 0.31, 0, 1), self.profile, self.context, self.driven)
        self.assertIsNone(risk.blink_bpm)

    def test_unknown_samples_do_not_make_full_valid_window(self):
        window = PerceptionWindow()
        for i in range(151):
            eye = "unknown" if 60 <= i < 90 else "open"
            risk = window.update(Frame(i, i / 5, eye, None if eye == "unknown" else 0.31, 0, None),
                                 self.profile, self.context, self.driven)
        self.assertIsNone(risk.blink_bpm)

    def test_legacy_original_clip_still_reproduces(self):
        result = evaluate(list(read_frames(ROOT / "agent/demo_events.jsonl")),
                          self.profile, self.context, self.driven, "personal_4s")
        self.assertEqual(result["first_preventive_s"], 4.0)
        self.assertEqual(result["first_sustained_closure_s"], 6.2)

    def test_read_frames_carries_presentation(self):
        first = next(read_frames(ROOT / "agent/demo_events.jsonl"))
        self.assertIsNotNone(first.presentation)
        self.assertEqual(first.presentation["ear_trend"], first.ear)
        self.assertIn(first.presentation["quality"], ("ok", "low", "unknown"))
        self.assertTrue(first.presentation["blink_count_experimental"])

    def test_cli_default_and_legacy_entry_points(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            command = [sys.executable, str(ROOT / "agent/dms_agent.py"), "--output-dir", folder]
            current = subprocess.run(command, check=True, capture_output=True, text=True).stdout
            legacy = subprocess.run(command + ["--blink-window-s", "4"],
                                    check=True, capture_output=True, text=True).stdout
        self.assertIn("Preventive alert: none", current)
        self.assertIn("Preventive alert: f20 at 4.00s", legacy)
        self.assertIn("Strong warnings: f31 at 6.20s, f42 at 8.40s", current)

    def test_matching_is_one_to_one(self):
        result = match_events([(1, 2, 0, 1), (1.1, 2.1, 2, 3)], [(1, 2, 0, 1)])
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (1, 1, 0))

    def test_missing_and_extra_events_are_counted(self):
        result = match_events([(3, 4, 0, 1)], [(1, 2, 0, 1)])
        self.assertEqual((result["tp"], result["fp"], result["fn"]), (0, 1, 1))


if __name__ == "__main__":
    unittest.main()
