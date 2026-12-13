"""Resolve preregistered source IDs; eligibility never uses predicted scores."""

import json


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
