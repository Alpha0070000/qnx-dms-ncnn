"""Build a clearly synthetic 60-second policy demo after the 30-second-window fix.

This exercises the state machine, not fatigue prediction accuracy. No real
video is stretched or relabeled. Rapid 30/min blinks supply an explicit
baseline deviation; later long closures and the driver reply are scripted.
"""

import argparse
import contextlib
import json
from pathlib import Path

from dms_agent import Frame, read_frames, replay
from driver_profile import fit_profile, generate_history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=Path('out/policy_demo'))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    frames = []
    count, last_closed, has_open = 0, False, False
    for i in range(300):
        ts = i/5
        closed = (i < 150 and i % 10 == 4) or 31 <= ts < 33 or 45 <= ts < 46
        if not closed and last_closed and has_open:
            count += 1
        frames.append(Frame(i, ts, 'closed' if closed else 'open', .22 if closed else .31, count, 1.))
        has_open = has_open or not closed
        last_closed = closed
    source = Path(__file__).with_name('demo_events.jsonl')
    open_ears = [f.ear for f in read_frames(source) if f.eye == 'open' and f.ear is not None]
    profile = fit_profile(generate_history(), open_ears, source)
    with (args.output_dir / 'policy_demo_events.jsonl').open('w', encoding='utf-8', newline='\n') as out:
        for f in frames:
            row = dict(frame=f.index, timestamp_s=f.ts, ear=f.ear, eye_state=f.eye,
                       blink_count=f.blink_count, head_move=f.head_move,
                       face_box=[80,40,240,220], synthetic=True)
            out.write(json.dumps(row,separators=(',',':'))+'\n')
    with (args.output_dir / 'policy_demo_transcript.txt').open('w', encoding='utf-8', newline='\n') as out, contextlib.redirect_stdout(out):
        print('SYNTHETIC POLICY DEMO. All eye states, closures, motion, context and reply are scripted.')
        print('Profile: 14 synthetic days, original measured EAR seed. No fatigue ground truth or real-world lead claim.')
        print('30 s observation window; blink rate 30/min until 30s. Scripted reply at 30.8s.')
        summary = replay(iter(frames), profile, scripted_reply_at_s=30.8)
        print('\n'+summary)
    print(summary)


if __name__ == '__main__':
    main()
