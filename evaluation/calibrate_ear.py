"""Fit on registered calibration sessions, then evaluate frozen policies once on holdout."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from statistics import fmean

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'agent'))
from ear_calibration import EarCalibration
from evaluate_independent import intervals, match_events, metrics

ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = ROOT / 'evaluation/calibration_protocol.json'


def text_sha(path):
    return hashlib.sha256(path.read_text(encoding='utf-8').encode('utf-8')).hexdigest()


def load_session(directory):
    rows = [json.loads(line) for line in (directory / 'raw-events.jsonl').read_text().splitlines()]
    times = json.loads((directory / 'times.json').read_text())
    if len(rows) != len(times) or any(r['frame'] != i for i, r in enumerate(rows)):
        raise ValueError('Telemetry does not match capture times')
    for row, ts in zip(rows, times):
        row['timestamp_s'] = ts
    tags = {}
    for line in (directory / 'source.tag').read_text().splitlines():
        fields = line.split(':')
        if len(fields) == 19 and not line.startswith('#'):
            tags[int(fields[0])] = fields
    # Some sessions omit initial annotations. Missing labels are never negatives.
    return rows, [tags.get(i) for i in range(len(rows))]


def score(rows, tags, prefix_s):
    times = [r['timestamp_s'] for r in rows]
    gaps = {i for i in range(1, len(rows)) if times[i] - times[i - 1] > .5}
    closed = [r['eye_state'] == 'closed' for r in rows]
    predicted_all = intervals(closed, times)
    predicted = [p for p in predicted_all if p[2] > 0 and p[3] < len(rows)
                 and rows[p[2]-1]['eye_state'] == 'open' and rows[p[3]]['eye_state'] == 'open'
                 and all(tag is not None for tag in tags[p[2]-1:p[3]+1])
                 and not any(p[2] <= i <= p[3] for i in gaps)]
    ids = [int(t[1]) if t is not None else -1 for t in tags]
    truth_all = []
    for blink_id in sorted(set(ids) - {-1}):
        truth_all += intervals([value == blink_id for value in ids], times)
    truth = [t for t in truth_all if t[2] > 0 and t[3] < len(rows) and times[t[2]] >= prefix_s
             and tags[t[2]-1] is not None and tags[t[3]] is not None
             and not any(t[2] <= i <= t[3] for i in gaps)]
    eligible = [i for i, tag in enumerate(tags) if tag is not None and times[i] >= prefix_s and tag[4] != 'N' and tag[6] != 'N']
    actual = [t is not None and t[3] == 'C' and t[5] == 'C' for t in tags]
    tp = sum(closed[i] and actual[i] for i in eligible)
    fp = sum(closed[i] and not actual[i] for i in eligible)
    fn = sum(not closed[i] and actual[i] for i in eligible)
    return dict(frames=len(rows), evaluated_visible_frames=len(eligible),
                coverage=sum(rows[i]['eye_state'] != 'unknown' for i in eligible) / len(eligible) if eligible else 0,
                baseline=next((r.get('ear_baseline') for r in rows if r.get('ear_baseline') is not None), None),
                threshold=next((r.get('ear_threshold') for r in rows if r.get('ear_threshold') is not None), None),
                blink_events={**match_events(predicted, truth), 'predicted_complete':len(predicted), 'truth_complete':len(truth)},
                frame_fully_closed={**metrics(tp, fp, fn), 'tn':sum(not closed[i] and not actual[i] for i in eligible)},
                capture_gaps_over_half_second=len(gaps))


def classify(rows, p, absolute=None):
    policy = EarCalibration(p)
    output = [policy.update(row) for row in rows]
    if absolute is not None:
        for r in output:
            valid = r['timestamp_s'] >= p['prefix_s'] and r['ear'] is not None
            value = r['ear'] if absolute == .291 else r['ear_filtered']
            r['eye_state'] = ('closed' if value < absolute else 'open') if valid else 'unknown'
            r['ear_threshold'] = absolute if valid else None
    return output


def aggregate(results):
    return {'macro_event_f1':fmean(r['blink_events']['f1'] or 0 for r in results.values()),
            'macro_frame_f1':fmean(r['frame_fully_closed']['f1'] or 0 for r in results.values()),
            'event_tp':sum(r['blink_events']['tp'] for r in results.values()),
            'event_fp':sum(r['blink_events']['fp'] for r in results.values()),
            'event_fn':sum(r['blink_events']['fn'] for r in results.values())}


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8', newline='\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', choices=['calibration', 'test'], required=True)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads(PROTOCOL.read_text())
    args.output_dir.mkdir(parents=True, exist_ok=True)
    params_path = args.output_dir / 'ear_parameters.json'
    data = {str(v):load_session(args.work_dir / str(v)) for v in protocol[args.split + '_video_ids']}
    base = {k:protocol[k] for k in ['prefix_s', 'quantile', 'baseline_min_samples', 'median_window_s']}
    if args.split == 'calibration':
        grid, selected = [], {}
        for family in ['relative', 'absolute']:
            for value in protocol[family + '_candidates']:
                p = {**base, 'ratio':value if family == 'relative' else 1.0}
                result = {v:score(classify(rows, p, value if family == 'absolute' else None), tags, p['prefix_s'])
                          for v, (rows, tags) in data.items()}
                grid.append({'family':family, 'value':value, **aggregate(result)})
            candidates = [r for r in grid if r['family'] == family]
            selected[family] = max(candidates, key=lambda r:(r['macro_event_f1'], r['macro_frame_f1'], -r['event_fp'], -r['value']))
        parameters = {**base, 'ratio':selected['relative']['value'], 'absolute_comparator':selected['absolute']['value'],
                      'calibration_video_ids':protocol['calibration_video_ids'], 'test_video_ids':protocol['test_video_ids'],
                      'protocol_sha256':text_sha(PROTOCOL),
                      'code_sha256':{p.relative_to(ROOT).as_posix():text_sha(p)
                                     for p in [Path(__file__), ROOT/'agent/ear_calibration.py']},
                      'selection':selected}
        dump(params_path, parameters)
        dump(args.output_dir / 'calibration_grid.json', grid)
    parameters = json.loads(params_path.read_text())
    if parameters['protocol_sha256'] != text_sha(PROTOCOL):
        raise ValueError('Protocol changed after fitting')
    for name, sha in parameters['code_sha256'].items():
        if text_sha(ROOT/name) != sha:
            raise ValueError('Code changed after fitting')
    target = args.output_dir / (args.split + '_summary.json')
    if args.split == 'test' and target.exists():
        raise ValueError('Holdout was already scored. Keep the original result; do not retune.')
    results = {}
    for name, absolute in [('legacy_0.291', .291), ('fitted_absolute', parameters['absolute_comparator']), ('relative', None)]:
        scored = {}
        for video, (rows, tags) in data.items():
            output = classify(rows, parameters, absolute)
            scored[video] = score(output, tags, parameters['prefix_s'])
            if name == 'relative':
                with (args.output_dir / f'video{video}_calibrated.jsonl').open('w', encoding='utf-8', newline='\n') as out:
                    for row in output:
                        out.write(json.dumps(row, separators=(',', ':'), allow_nan=False)+'\n')
        results[name] = {'videos':scored, 'aggregate':aggregate(scored)}
    dump(target, results)
    print(json.dumps({'split':args.split, 'ratio':parameters['ratio'], 'results':{k:v['aggregate'] for k,v in results.items()}}, indent=2))


if __name__ == '__main__':
    main()
