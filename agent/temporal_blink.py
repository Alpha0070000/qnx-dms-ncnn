"""A causal dip/recovery blink channel, separate from the prior closure state.

All reference quantiles use prior samples only. A candidate freezes its
reference, preventing a sustained low signal from lowering its own recovery
threshold. Only a recovered interval within fitted duration bounds increments
blink_count. The original eye_state classifier is composed unchanged.
"""

from collections import deque
from statistics import median

from ear_calibration import EarCalibration, quantile


class TemporalBlink:
    def __init__(self, parameters):
        self.p = parameters
        self.closure = EarCalibration(parameters['closure_parameters'])
        self.recent, self.history = deque(), deque()
        self.previous_ts = None
        self.candidate = None
        self.suppressed = False
        self.seen_open = False
        self.blink_count = 0

    def update(self, row):
        result = self.closure.update(row)
        ts = float(row['timestamp_s'])
        p = self.p
        gap = self.previous_ts is not None and ts-self.previous_ts > .5
        valid = result['ear_filtered'] is not None
        event = None
        state = 'unknown'
        baseline = None
        if gap or not valid:
            self.recent.clear(); self.history.clear()
            self.candidate = None
            self.suppressed = self.seen_open = False
        if valid:
            self.recent.append((ts,row['ear']))
            while self.recent and self.recent[0][0] < ts-p['blink_median_s']-1e-9:
                self.recent.popleft()
            value = median(v for _,v in self.recent)
            while self.history and self.history[0][0] < ts-p['history_s']:
                self.history.popleft()
            if len(self.history) >= 3:
                baseline = quantile([v for _,v in self.history],p['blink_quantile'])
            if result['calibration_state'] == 'ready' and baseline is not None:
                if self.suppressed:
                    if value >= baseline:
                        self.suppressed = False
                        self.seen_open = True
                        state = 'open'
                elif self.candidate is not None:
                    start, first, reference = self.candidate
                    duration = ts-start
                    if duration > p['max_blink_s']+1e-9:
                        self.candidate = None
                        self.suppressed = True
                        self.seen_open = False
                    elif value >= min(1.,p['blink_ratio']+.01)*reference:
                        if duration+1e-9 >= p['min_blink_s']:
                            self.blink_count += 1
                            event = [start,ts,first,row['frame']]
                        self.candidate = None
                        self.seen_open = True
                        state = 'open'
                    else:
                        state = 'closed'
                elif value < p['blink_ratio']*baseline:
                    if self.seen_open:
                        self.candidate = (ts,row['frame'],baseline)
                    state = 'closed'
                else:
                    self.seen_open = True
                    state = 'open'
            self.history.append((ts,value))
        else:
            value = None
        self.previous_ts = ts
        result.update(blink_count=self.blink_count,blink_candidate_state=state,
                      blink_ear_filtered=value,blink_baseline=baseline,
                      blink_event=event,policy_family='temporal_blink')
        return result
