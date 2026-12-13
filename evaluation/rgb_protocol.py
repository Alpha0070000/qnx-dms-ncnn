"""Resolve preregistered source IDs; eligibility never uses predicted scores."""

import json
import hashlib


def reject_tracking_on_test(track,split):
    """The IoU tracker is calibration-only; never run it on the independent test split."""
    if track and split=='test':
        raise ValueError('--track is calibration-only; the independent test split is never decoded with tracking')


def registered_ids(protocol,work,split):
    if split=='calibration':return protocol['initial_calibration_candidates']['video_ids']
    base=protocol['holdout']['video_ids']
    rule=protocol['holdout_eyewear_supplement'];order=rule['ordered_candidate_ids']
    audit=json.loads((work/'test_supplement_eyewear_eligibility.json').read_text(encoding='utf-8'))
    if set(audit)!={str(i) for i in order[:len(audit)]}:raise ValueError('Supplement eligibility audit must be an unbroken registered numeric prefix')
    if any(v['glasses'] not in ['yes','no','opaque','unclear'] for v in audit.values()):raise ValueError('Unknown eyewear category')
    eligible=[i for i in order if str(i) in audit and audit[str(i)]['glasses']=='yes']
    quota=rule['target_clear_glasses_clips']
    if len(eligible)<quota and len(audit)!=len(order):raise ValueError('Complete eligibility prefix until quota or full pool exhaustion')
    return base+eligible[:quota]


def require_frozen(root):
    frozen=json.loads((root/'evaluation/results/rgb_sequence/frozen.json').read_text(encoding='utf-8'))
    protocol=root/'evaluation/rgb_sequence_protocol.json'
    if hashlib.sha256(protocol.read_text(encoding='utf-8').encode()).hexdigest()!=frozen['protocol_sha256']:
        raise ValueError('Protocol changed after freeze')
    for name,expected in frozen['code_sha256'].items():
        if hashlib.sha256((root/name).read_text(encoding='utf-8').encode()).hexdigest()!=expected:
            raise ValueError('Frozen source changed: '+name)
    return frozen
