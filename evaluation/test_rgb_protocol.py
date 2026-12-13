"""cv2-free guards for the independent-test split (no video decoding)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rgb_protocol import reject_tracking_on_test


class TrackingSplitGuardTests(unittest.TestCase):
    def test_tracking_is_rejected_on_test(self):
        with self.assertRaises(ValueError):
            reject_tracking_on_test(True, "test")

    def test_tracking_is_allowed_on_calibration(self):
        self.assertIsNone(reject_tracking_on_test(True, "calibration"))

    def test_test_split_is_allowed_without_tracking(self):
        self.assertIsNone(reject_tracking_on_test(False, "test"))


if __name__ == "__main__":
    unittest.main()
