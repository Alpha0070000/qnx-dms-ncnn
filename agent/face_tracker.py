"""Causal face-track selection for multi-person clips.

Replaces largest-face-per-frame selection with IoU-continuity tracking so the
pipeline locks a single person across frames instead of flipping between people
on camera cuts or overlapping faces. Selection is causal: only the previous
frame's chosen box is used, never publisher boxes or landmarks.
"""


def box_iou(a, b):
    if a is None or b is None:
        return 0.0
    x1 = max(a[0], b[0]); y1 = max(a[1], b[1])
    x2 = min(a[2], b[2]); y2 = min(a[3], b[3])
    overlap = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - overlap
    return overlap / union if union > 0 else 0.0


def _area(box):
    if box is None:
        return -1.0
    return (box[2] - box[0]) * (box[3] - box[1])


class FaceTracker:
    """Track one face across frames by IoU continuity.

    anchors to faces[0] (largest) on the first frame and after a gap or a
    failed match; otherwise keeps the face that best overlaps the previous
    chosen box, so a smaller same-person face is not abandoned for a larger
    different person.
    """

    def __init__(self, iou_threshold=0.3, max_gap_s=0.5):
        self.iou_threshold = float(iou_threshold)
        self.max_gap_s = float(max_gap_s)
        self.previous_box = None
        self.previous_timestamp = None

    def select(self, faces, timestamp):
        """Return (face_box, landmarks) for the tracked face, or (None, None).

        faces: iterable of dicts with 'face_box' [x1,y1,x2,y2] and
               'landmarks' (list or None). Empty/None faces reset the tracker.
        """
        if not faces:
            self.previous_box = None
            self.previous_timestamp = None
            return None, None
        faces = sorted(faces, key=lambda f: _area(f.get('face_box')), reverse=True)
        gap = (self.previous_timestamp is not None and
               timestamp - self.previous_timestamp > self.max_gap_s)
        if self.previous_box is None or gap:
            anchor = faces[0]
        else:
            best = None
            best_iou = -1.0
            for face in faces:
                box = face.get('face_box')
                if box is None:
                    continue
                iou = box_iou(self.previous_box, box)
                if iou > best_iou:
                    best_iou = iou
                    best = face
            if best is None or best_iou < self.iou_threshold:
                anchor = faces[0]  # lost the person; re-anchor to largest
            else:
                anchor = best
        box = anchor.get('face_box')
        landmarks = anchor.get('landmarks')
        if box is not None:
            self.previous_box = [float(v) for v in box]
            self.previous_timestamp = float(timestamp)
        return box, landmarks
