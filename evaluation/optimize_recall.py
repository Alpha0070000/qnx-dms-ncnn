"""Calibration-only recall optimization, followed by one frozen new holdout run."""

import argparse
import itertools
import json
import sys
from pathlib import Path
from statistics import fmean

from calibrate_ear import ROOT, aggregate, classify, dump, load_session, score, text_sha
from evaluate_independent import intervals, match_events

sys.path.insert(0,str(ROOT/'agent'))
from adaptive_ear import make_policy

PROTOCOL = Path(__file__).with_name('recall_protocol.json')


def predict(rows, parameters):
    policy = make_policy(parameters)
    return [policy.update(r) for r in rows]


def score_policy(rows,tags,prefix_s):
    result = score(rows,tags,prefix_s)
    if rows[0].get('policy_family') != 'temporal_blink':
        return result
    times = [r['timestamp_s'] for r in rows]
    gaps = {i for i in range(1,len(rows)) if times[i]-times[i-1]>.5}
    ids = [int(t[1]) if t is not None else -1 for t in tags]
    truth = []
    for bid in sorted(set(ids)-{-1}):
        truth += intervals([value==bid for value in ids],times)
    truth = [t for t in truth if t[2]>0 and t[3]<len(rows) and t[0]>=prefix_s
             and tags[t[2]-1] is not None and tags[t[3]] is not None
             and not any(t[2]<=i<=t[3] for i in gaps)]
    predictions = [r['blink_event'] for r in rows if r.get('blink_event') is not None]
    predictions = [e for e in predictions if e[2]>0 and e[3]<len(rows)
                   and all(t is not None for t in tags[e[2]-1:e[3]+1])
                   and not any(e[2]<=i<=e[3] for i in gaps)]
    result['blink_events'] = {**match_events(predictions,truth),'predicted_complete':len(predictions),'truth_complete':len(truth)}
    result['blink_event_definition'] = 'confirmed causal dip/recovery interval with calibrated duration bounds'
    return result


def recall_aggregate(results):
    a = aggregate(results)
    events = [r['blink_events'] for r in results.values()]
    a['macro_event_f2'] = fmean(5*e['tp']/(5*e['tp']+e['fp']+4*e['fn']) if 5*e['tp']+e['fp']+4*e['fn'] else 0 for e in events)
    a['macro_recall'] = fmean(e['recall'] or 0 for e in events)
    a['pooled_precision'] = a['event_tp']/(a['event_tp']+a['event_fp']) if a['event_tp']+a['event_fp'] else 0
    a['min_video_precision'] = min(e['precision'] or 0 for e in events)
    return a


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split',choices=['calibration','test'],required=True)
    parser.add_argument('--work-dir',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,required=True)
    args = parser.parse_args()
    p = json.loads(PROTOCOL.read_text())
    args.output_dir.mkdir(parents=True,exist_ok=True)
    target = args.output_dir/(args.split+'_summary.json')
    if args.split == 'test' and target.exists():
        raise ValueError('Holdout already scored; preserve original results')
    parameters_path = args.output_dir/'parameters.json'
    code = [Path(__file__),ROOT/'agent/adaptive_ear.py',ROOT/'agent/temporal_blink.py',ROOT/'agent/ear_calibration.py',ROOT/'evaluation/calibrate_ear.py',ROOT/'evaluation/evaluate_independent.py',ROOT/'evaluation/results/calibrated/ear_parameters.json']
    if args.split == 'test':
        frozen = json.loads(parameters_path.read_text())
        if frozen['protocol_sha256'] != text_sha(PROTOCOL):raise ValueError('Changed protocol')
        for name,sha in frozen['code_sha256'].items():
            if text_sha(ROOT/name) != sha:raise ValueError(f'Changed frozen code: {name}')
    # Read no sessions outside the registered split.
    data = {str(v):load_session(args.work_dir/str(v)) for v in p[args.split+'_video_ids']}
    if args.split == 'calibration':
        candidates = p['temporal_candidates']
        grid = []
        old = json.loads((ROOT/'evaluation/results/calibrated/ear_parameters.json').read_text())
        keys = list(candidates)
        for values in itertools.product(*(candidates[k] for k in keys)):
            params = dict(zip(keys,values))
            params.update(policy_family='temporal_blink',closure_parameters={k:old[k] for k in ['prefix_s','quantile','baseline_min_samples','median_window_s','ratio']})
            results = {v:score_policy(predict(rows,params),tags,p['prefix_s']) for v,(rows,tags) in data.items()}
            grid.append({'parameters':params,**recall_aggregate(results)})
        feasible = [r for r in grid if r['pooled_precision'] >= .50 and r['min_video_precision'] >= .35]
        if feasible:
            best = max(feasible,key=lambda r:(r['macro_event_f2'],r['macro_recall'],r['macro_event_f1'],r['macro_frame_f1'],-r['event_fp']))
        else:
            best = max(grid,key=lambda r:r['macro_event_f1'])
        frozen = {**best['parameters'],'selection':best,'precision_constraint_met':bool(feasible),
                  'protocol_sha256':text_sha(PROTOCOL),
                  'code_sha256':{f.relative_to(ROOT).as_posix():text_sha(f) for f in code}}
        dump(parameters_path,frozen)
        dump(args.output_dir/'candidate_grid.json',grid)
    previous = json.loads((ROOT/'evaluation/results/calibrated/ear_parameters.json').read_text())
    results = {}
    for policy in ['raw_0.291','previous_absolute','previous_relative','selected']:
        videos = {}
        for video,(rows,tags) in data.items():
            output = predict(rows,frozen) if policy=='selected' else classify(rows,previous,.291 if policy=='raw_0.291' else previous['absolute_comparator'] if policy=='previous_absolute' else None)
            videos[video] = score_policy(output,tags,p['prefix_s'])
            if policy == 'selected':
                with (args.output_dir/f'video{video}_events.jsonl').open('w',encoding='utf-8',newline='\n') as out:
                    for row in output:out.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
        results[policy]={'videos':videos,'aggregate':recall_aggregate(videos)}
    dump(target,results)
    print(json.dumps({'split':args.split,'selected':frozen['selection'],'precision_constraint_met':frozen['precision_constraint_met'],
                      'results':{k:v['aggregate'] for k,v in results.items()}},indent=2))


if __name__ == '__main__':
    main()
