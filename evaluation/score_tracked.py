"""Score the tracked (IoU-continuity) localization against MPEblink calibration.

Reads `run_rgb_sequence.py --track` output from inference_tracked/ and compares
the same three policy families as the initial study: selected CNN appearance,
relative temporal EAR, and fixed EAR 0.291. Calibration only; never touches the
independent test set. Writes nothing under results/ and never modifies frozen.json.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'agent'))
sys.path.insert(0, str(ROOT / 'evaluation'))
from rgb_protocol import registered_ids
from score_rgb_sequence import load_video, predict, predict_ear, predict_fixed_ear, score, aggregate

PROTOCOL = ROOT / 'evaluation/rgb_sequence_protocol.json'
FROZEN = ROOT / 'evaluation/results/rgb_sequence/frozen.json'
RECALL_PARAMS = ROOT / 'evaluation/results/recall/parameters.json'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir', type=Path, required=True)
    args = p.parse_args()
    work = args.work_dir
    protocol = json.loads(PROTOCOL.read_text(encoding='utf-8'))
    frozen = json.loads(FROZEN.read_text(encoding='utf-8'))
    ids = registered_ids(protocol, work, 'calibration')
    audit = json.loads((work / 'calibration_eyewear_audit.json').read_text(encoding='utf-8'))
    eyewear = [str(sid) for sid in ids if audit[str(sid)]['glasses'] == 'yes']

    data = {str(sid): load_video(work, 'calibration', str(sid), 'inference_tracked') for sid in ids}
    selected = frozen['comparators']['selected']
    prior_ear = json.loads(RECALL_PARAMS.read_text(encoding='utf-8'))
    policies = {
        'cnn_selected_tracked': lambda d: predict(d, selected),
        'relative_ear_tracked': lambda d: predict_ear(d, prior_ear),
        'fixed_ear_0291_tracked': predict_fixed_ear,
    }

    report = {}
    for name, fn in policies.items():
        videos = {sid: score(d, fn(d)) for sid, d in data.items()}
        pooled = aggregate(videos, 'iou_01')
        glasses = aggregate({sid: videos[sid] for sid in eyewear}, 'iou_01')
        report[name] = dict(pooled=pooled, glasses=glasses)
        print(f"{name}: pooled P {pooled['precision']:.2%} R {pooled['recall']:.2%} F1 {pooled['f1']:.2%} "
              f"| glasses P {glasses['precision']:.2%} R {glasses['recall']:.2%} F1 {glasses['f1']:.2%}", flush=True)
    print(json.dumps(report, indent=2, default=float))


if __name__ == '__main__':
    main()
