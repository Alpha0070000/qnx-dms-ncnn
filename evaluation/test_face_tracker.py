import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agent'))
from face_tracker import FaceTracker, box_iou


def face(x1, y1, x2, y2, landmarks=None):
    return {'face_box': [x1, y1, x2, y2], 'face_score': 0.9, 'landmarks': landmarks}


class TestBoxIoU(unittest.TestCase):
    def test_identical(self):
        self.assertAlmostEqual(box_iou([0, 0, 10, 10], [0, 0, 10, 10]), 1.0)

    def test_disjoint(self):
        self.assertAlmostEqual(box_iou([0, 0, 10, 10], [20, 20, 30, 30]), 0.0)

    def test_none(self):
        self.assertAlmostEqual(box_iou(None, [0, 0, 10, 10]), 0.0)


class TestFaceTracker(unittest.TestCase):
    def test_empty_resets(self):
        t = FaceTracker()
        self.assertEqual(t.select([face(0, 0, 10, 10)], 0.0), ([0, 0, 10, 10], None))
        self.assertEqual(t.select([], 0.1), (None, None))
        self.assertIsNone(t.previous_box)

    def test_first_frame_anchors_largest(self):
        t = FaceTracker()
        box, _ = t.select([face(0, 0, 10, 10), face(50, 50, 100, 100)], 0.0)
        self.assertEqual(box, [50, 50, 100, 100])

    def test_continuity_keeps_smaller_same_person(self):
        t = FaceTracker()
        # Frame 0: person A large (10x10), person B small.
        t.select([face(0, 0, 100, 100, 'A'), face(200, 200, 210, 210, 'B')], 0.0)
        # Frame 1: B becomes larger than A. Continuity must retain A even
        # though largest-face selection would now choose B.
        faces = [face(5, 5, 95, 95, 'A'), face(200, 200, 400, 400, 'B')]
        box, landmarks = t.select(faces, 0.04)
        self.assertEqual(box, [5, 5, 95, 95])
        self.assertEqual(landmarks, 'A')

    def test_gap_reanchors_largest(self):
        t = FaceTracker()
        t.select([face(0, 0, 100, 100, 'A'), face(200, 200, 210, 210, 'B')], 0.0)
        # After a >0.5s gap, abandon the previous person and re-anchor to the
        # now-largest face (B), even though it is a different person.
        box, _ = t.select([face(0, 0, 30, 30, 'A'), face(200, 200, 260, 260, 'B')], 1.0)
        self.assertEqual(box, [200, 200, 260, 260])

    def test_failed_match_reanchors_largest(self):
        t = FaceTracker()
        t.select([face(0, 0, 100, 100, 'A')], 0.0)
        # All candidates far away (IoU ~0) -> re-anchor to largest (the 60x60).
        box, _ = t.select([face(500, 500, 520, 520, 'far'), face(800, 800, 860, 860, 'B')], 0.04)
        self.assertEqual(box, [800, 800, 860, 860])


if __name__ == '__main__':
    unittest.main()
