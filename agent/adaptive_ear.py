"""Causal EAR baseline adaptation fitted only on separate calibration clips.

Classify against a baseline derived from PRIOR predicted-open samples.
Current measurements enter that history only after classification. Baseline
updates freeze during predicted closure; neither labels nor future frames
are inputs. A missing/gapped stream clears adaptation history, not the last
known baseline. The original startup warmup and unknown-state rules remain.
"""

import argparse
import json
from collections import deque
from pathlib import Path

from ear_calibration import EarCalibration, quantile


class AdaptiveEar(EarCalibration):
    def __init__(self, parameters):
        super().__init__(parameters)
        self.open_history = deque()

    def update(self, row):
        ts = float(row['timestamp_s'])
        p = self.parameters
        if self.previous_ts is not None and ts - self.previous_ts > .5:
            self.open_history.clear()
        cutoff = ts - p.get('history_s', 0.)
        while self.open_history and self.open_history[0][0] < cutoff:
            self.open_history.popleft()
        adapted = False
        if (p['baseline_mode'] == 'rolling_open' and self.frozen
                and self.previous_eye != 'closed' and len(self.open_history) >= 3):
            self.baseline = quantile([v for _,v in self.open_history], p['quantile'])
            self.threshold = self.baseline * p['ratio']
            adapted = True
        result = super().update(row)
        if result['ear_filtered'] is not None and (not self.frozen or result['eye_state'] == 'open'):
            self.open_history.append((ts,result['ear_filtered']))
        result['baseline_mode'] = p['baseline_mode']
        result['baseline_adapted'] = adapted
        return result


def make_policy(parameters):
    if parameters.get('policy_family') == 'temporal_blink':
        from temporal_blink import TemporalBlink
        return TemporalBlink(parameters)
    return AdaptiveEar(parameters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--events',type=Path,required=True)
    parser.add_argument('--parameters',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--timestamps-json',type=Path)
    args = parser.parse_args()
    if args.events.resolve() == args.output.resolve():
        parser.error('Preserve raw events; use a separate output path')
    policy = make_policy(json.loads(args.parameters.read_text()))
    rows = [json.loads(l) for l in args.events.read_text().splitlines()]
    if args.timestamps_json:
        times = json.loads(args.timestamps_json.read_text())
        if len(times) != len(rows):
            raise ValueError('Capture timestamps do not match raw frames')
        for row,ts in zip(rows,times):row['timestamp_s'] = ts
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('w',encoding='utf-8',newline='\n') as out:
        for row in rows:out.write(json.dumps(policy.update(row),separators=(',',':'),allow_nan=False)+'\n')
    print(f'Complete confirmed blinks={policy.blink_count}')


if __name__ == '__main__':
    main()
