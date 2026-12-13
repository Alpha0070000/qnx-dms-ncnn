"""Presentation layer: eye state as an EAR trend with an explicit quality flag.

The P1 downgrade from a blink-count presentation. Each emitted perception row
gains an ``ear_trend`` (the smoothed EAR), an ``ear_state`` state estimate and a
``quality`` flag (``ok`` | ``low`` | ``unknown``); ``blink_count`` is marked
``experimental``. Nothing here feeds back into classification or scoring, and
no thresholds, models, landmarks or QNX perception are touched.
"""

import argparse
import json
import math
from pathlib import Path


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def quality(ear_trend, eye_state, *, calibration_state=None, paired_valid=None, face_present=True):
    """Return ``ok`` | ``low`` | ``unknown`` for one frame.

    unknown: no face/landmarks/EAR, or the EAR session is still warming up (the
             first ~10 s) or has no baseline yet.
    low:     a face and EAR are present but not both eye crops are valid, so the
             per-eye appearance signal is coverage-degraded.
    ok:      a face and EAR are present, and both eye crops are valid or the
             paired-crop signal is not part of this pipeline.
    """
    if not face_present or not _number(ear_trend) or eye_state is None:
        return 'unknown'
    if calibration_state is not None and calibration_state != 'ready':
        return 'unknown'
    if paired_valid is False:
        return 'low'
    return 'ok'


def _paired_valid(pair):
    if pair is None:
        return None
    return len(pair) > 0 and all(v is not None and _number(v) for v in pair)


def present(row):
    """Return a copy of a perception row with EAR-trend + quality fields."""
    trend = row.get('ear_filtered', row.get('ear'))
    face_present = row['face_box'] is not None if 'face_box' in row else True
    out = dict(row)
    out['ear_trend'] = trend
    out['ear_state'] = row.get('eye_state')
    out['quality'] = quality(trend, row.get('eye_state'),
                             calibration_state=row.get('calibration_state'),
                             paired_valid=_paired_valid(row.get('eye_probabilities')),
                             face_present=face_present)
    if 'blink_count' in out:
        out['blink_count_experimental'] = True
    return out


def main():
    parser = argparse.ArgumentParser(description='Add EAR-trend + quality presentation fields to an events stream.')
    parser.add_argument('--events', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.events.resolve() == args.output.resolve():
        parser.error('Preserve raw events; choose a separate output path')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.events.open(encoding='utf-8') as source, args.output.open('w', encoding='utf-8', newline='\n') as out:
        for line in source:
            out.write(json.dumps(present(json.loads(line)), separators=(',', ':'), allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
