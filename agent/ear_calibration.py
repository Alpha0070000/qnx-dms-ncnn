"""Causal, label-free session warmup for a separately fitted EAR ratio.

Fit ratio on calibration videos only. Deployment uses P90 of valid EAR in the
first 10 seconds, then freezes threshold = ratio * baseline for this session.
Warmup is unknown, never retrospectively classified. This assumes the driver
has open eyes during most of warmup; it is not an eye-closure probability.
"""

import argparse
import json
import math
from collections import deque
from pathlib import Path
from statistics import median


def quantile(values, q):
    values = sorted(values)
    position = (len(values) - 1) * q
    lower = int(position)
    fraction = position - lower
    return values[lower] * (1 - fraction) + values[min(lower + 1, len(values) - 1)] * fraction


class EarCalibration:
    def __init__(self, parameters):
        self.parameters = parameters
        self.prefix = []
        self.start = self.previous_ts = None
        self.baseline = self.threshold = None
        self.frozen = False
        self.previous_eye = 'unknown'
        self.blink_count = 0
        self.complete_start = False
        self.recent = deque()

    def update(self, row):
        ts = float(row['timestamp_s'])
        if not math.isfinite(ts) or (self.previous_ts is not None and ts <= self.previous_ts):
            raise ValueError('Capture times must be finite and strictly increasing')
        if self.start is None:
            self.start = ts
        ear = row['ear']
        valid = ear is not None and math.isfinite(ear) and 0 < ear <= 1
        gap = self.previous_ts is not None and ts - self.previous_ts > .5
        if gap or not valid:
            self.recent.clear()
        if valid:
            self.recent.append((ts, ear))
        while self.recent and self.recent[0][0] < ts - self.parameters.get('median_window_s', 0.) - 1e-9:
            self.recent.popleft()
        filtered = median(v for _, v in self.recent) if valid else None
        elapsed = ts - self.start
        p = self.parameters
        if elapsed < p['prefix_s']:
            if valid:
                self.prefix.append(filtered)
        elif not self.frozen:
            self.frozen = True
            if len(self.prefix) >= p['baseline_min_samples']:
                self.baseline = quantile(self.prefix, p['quantile'])
                self.threshold = self.baseline * p['ratio']
        eye = ('closed' if filtered < self.threshold else 'open') if valid and self.threshold is not None else 'unknown'
        if gap:
            self.previous_eye = 'unknown'
            self.complete_start = False
        if eye == 'closed' and self.previous_eye != 'closed':
            self.complete_start = self.previous_eye == 'open'
        if eye == 'open' and self.previous_eye == 'closed' and self.complete_start:
            self.blink_count += 1
        if eye == 'unknown':
            self.complete_start = False
        self.previous_eye, self.previous_ts = eye, ts
        output = {k: v for k, v in row.items() if k not in ('event', 'closure_s')}
        output.update(eye_state=eye, blink_count=self.blink_count, ear_filtered=filtered,
                      ear_baseline=self.baseline, ear_threshold=self.threshold,
                      calibration_state='ready' if self.threshold is not None else 'unavailable' if self.frozen else 'warming_up')
        return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--events', type=Path, required=True)
    parser.add_argument('--parameters', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timestamps-json', type=Path,
                        help='Optional original capture-time array for native-rate evaluation')
    args = parser.parse_args()
    if args.output.resolve() == args.events.resolve():
        parser.error('Preserve raw perception; choose a separate output path')
    policy = EarCalibration(json.loads(args.parameters.read_text()))
    times = json.loads(args.timestamps_json.read_text()) if args.timestamps_json else None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.events.open(encoding='utf-8') as source, args.output.open('w', encoding='utf-8', newline='\n') as out:
        count = 0
        for i, line in enumerate(source):
            row = json.loads(line)
            if times is not None:
                row['timestamp_s'] = times[i]
            out.write(json.dumps(policy.update(row), separators=(',', ':'), allow_nan=False) + '\n')
            count += 1
    if times is not None and count != len(times):
        raise ValueError('Capture-time array length differs from the perception stream')
    print(f'baseline={policy.baseline} threshold={policy.threshold} complete_blinks={policy.blink_count}')


if __name__ == '__main__':
    main()
