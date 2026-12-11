"""Check frozen blink-counter integration against synthetic normal-blink phases."""

import json
from pathlib import Path
from random import Random

from evaluate_scenarios import CONTEXTS, evaluate, fit_profile, generate_history, synthetic_frames, Frame
from optimize_recall import predict


def main():
    root=Path(__file__).resolve().parents[1]
    results=root/'evaluation/results/recall'
    parameters=json.loads((results/'parameters.json').read_text())
    source=root/'agent/demo_events.jsonl'
    seed_rows=[json.loads(l) for l in source.read_text().splitlines()]
    profile=fit_profile(generate_history(),[r['ear'] for r in seed_rows if r['eye_state']=='open'],source)
    context,driven=CONTEXTS['night_highway_hot_100']
    rng=Random(20261211)
    trials=[]
    for _ in range(100):
        phase=rng.uniform(0,60/14)
        original=synthetic_frames('regular_blinks',phase)
        raw=[dict(frame=f.index,timestamp_s=f.ts,ear=f.ear,head_move=f.head_move,eye_state=f.eye,blink_count=f.blink_count) for f in original]
        detected=predict(raw,parameters)
        frames=[Frame(r['frame'],r['timestamp_s'],r['eye_state'],r['ear'],r['blink_count'],r['head_move']) for r in detected]
        trials.append(dict(phase_s=phase,**evaluate(frames,profile,context,driven,'personal_30s')))
    summary={'synthetic':True,'fps':5,'duration_s':120,'blink_bpm':14,'closed_samples_per_blink':1,
             'phase_seed':20261211,'trials':100,
             'preventive_alert_trials':sum(t['first_preventive_s'] is not None for t in trials),
             'sustained_closure_trials':sum(t['first_sustained_closure_s'] is not None for t in trials),
             'caveat':'Specific synthetic one-sample 5fps blinks, not real-driver false-alarm rates; no parameter changes from this check.',
             'details':trials}
    (results/'policy_integration.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:v for k,v in summary.items() if k!='details'},indent=2))


if __name__=='__main__':main()
