"""Render a narrated, evidence-based submission video from retained telemetry.

Requires Pillow, FFmpeg and Windows Microsoft Zira Desktop for narration.
Public Pexels raw BGR is optional; without it the measured trace still renders.
No test labels or source dataset frames are needed to render this video.
"""

import argparse
import json
import re
import subprocess
import textwrap
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BG, FG, MUTED, TEAL, GOLD = '#0b1523', '#ecf1f5', '#a8b6c7', '#62dfc4', '#ffba69'
FONTS = {n:ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', n) for n in (16,18,20,22,26,30,38,44)}


def text(draw, xy, value, size=22, color=FG):
    draw.text(xy, str(value), font=FONTS[size], fill=color)


def paragraph(draw, xy, value, width=80, size=22, color=FG):
    for i, line in enumerate(textwrap.wrap(value, width)):
        text(draw, (xy[0], xy[1]+i*(size+10)), line, size, color)


def base(title, subtitle, idx):
    im = Image.new('RGB',(1280,720),BG)
    d = ImageDraw.Draw(im)
    text(d,(48,23),'GUARDIAN AGENT  /  QNX 8.0',18,TEAL)
    text(d,(48,60),title,38)
    text(d,(48,119),subtitle,20,MUTED)
    d.line((48,157,1230,157),fill='#344355')
    text(d,(48,680),'Personal project | public / synthetic data | deterministic policy | no LLM',16,MUTED)
    text(d,(1180,680),f'{idx+1}/7',16,MUTED)
    return im,d


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',type=Path,required=True)
    p.add_argument('--raw-bgr',type=Path)
    p.add_argument('--ffmpeg',default='ffmpeg')
    args = p.parse_args()
    out = args.output_dir.resolve(); out.mkdir(parents=True,exist_ok=True)
    result = ROOT/'evaluation/results/calibrated'
    summary = json.loads((result/'test_summary.json').read_text())
    params = json.loads((result/'ear_parameters.json').read_text())
    old, new = summary['legacy_0.291']['aggregate'], summary['relative']['aggregate']
    def pooled(a):
        tp,fp,fn = a['event_tp'],a['event_fp'],a['event_fn']
        precision = f'{100*tp/(tp+fp):.1f}%' if tp+fp else 'n/a'
        recall = f'{100*tp/(tp+fn):.1f}%' if tp+fn else 'n/a'
        f1 = f'{200*tp/(2*tp+fp+fn):.1f}%' if 2*tp+fp+fn else 'n/a'
        return f'P {precision} | R {recall} | F1 {f1}'
    narration = [
        'Guardian Agent explores personalized driver monitoring on QNX eight. Lightweight perception produces structured events. A host side Python agent learns a synthetic driver profile and runs an explicit risk policy. This is an offline prototype, not a validated vehicle safety system.',
        'The measured QNX pipeline runs R F B face detection, P F L D landmarks, and eye aspect ratio. These are the original fifty two source frames with measured overlays. The threshold was calibrated on this footage. The old two point two second warning claim has been withdrawn from the current default.',
        'The profile comes from fourteen synthetic days and twenty eight trips, with a fixed random seed. It recovers the injected effects of night driving, cabin heat, and city roads. The open eye baseline is seeded from measured QNX output. This demonstrates the learning mechanism, not real driver prediction accuracy.',
        f'A frozen absolute threshold failed on independent footage. We preregistered a new split. Videos two and three are calibration. Videos four and eight are held out. A causal median filter suppresses short spikes. After a ten second unlabeled baseline, the threshold freezes. The ratio, {params["ratio"]:.3f}, was selected only on calibration labels.',
        f'On the held out videos, the old threshold produced {old["event_fp"]} false blink events and missed {old["event_fn"]}. The relative policy produced {new["event_fp"]} false events and missed {new["event_fn"]}. These are native Windows inference results. The split is by video, not verified by person. Blink labels do not validate fatigue prediction.',
        'This separate sixty second policy replay is entirely synthetic. After thirty seconds of observation, rapid blinks plus the learned high risk context trigger a reminder, a rest stop lookup, and cooling. A scripted driver reply briefly defers escalation. Worsening closure restores the strong warning. Subsequent reopening is observed, not proof that the intervention worked.',
        'The repository includes frozen protocols, calibration grids, held out results, regression checks, and reproducible commands. Limitations remain: startup calibration, pose and lighting shifts, sparse sampling, synthetic history, and no fatigue ground truth. QNX timing is from T C G software emulation and does not establish online performance.'
    ]
    minimum = [15,21,19,26,23,30,18]
    segments = [dict(narration=n) for n in narration]
    (out/'segments.json').write_text(json.dumps(segments,indent=2)+'\n',encoding='utf-8')
    subprocess.run(['powershell.exe','-NoProfile','-File',str(ROOT/'demo/narrate.ps1'),
                    '-SegmentsJson',str(out/'segments.json'),'-OutputDirectory',str(out)],check=True)
    durations = []
    for i in range(7):
        with wave.open(str(out/f'voice-{i}.wav')) as wav:
            durations.append(max(minimum[i],wav.getnframes()/wav.getframerate()+1.5))
    if sum(durations) > 180:
        raise ValueError(f'Narration exceeds submission limit: {sum(durations)}')
    old_rows = [json.loads(l) for l in (ROOT/'agent/demo_events.jsonl').read_text().splitlines()]
    policy_rows = [json.loads(l) for l in (result/'policy_demo_events.jsonl').read_text().splitlines()]
    transcript = (result/'policy_demo_transcript.txt').read_text()
    observations = [l for l in transcript.splitlines() if '] OBS ' in l]
    decisions = [l for l in transcript.splitlines() if any(s in l for s in ('TOOL ', 'DRIVER ', 'DEFERRED', 'RESUME ESCALATION', ' -> MONITORING'))]
    raw = args.raw_bgr.read_bytes() if args.raw_bgr else None
    def render(k,t):
        titles = ['Personalized monitoring, explicit decisions','Measured perception on QNX','Learning a driver profile','Repairing threshold transfer','Held-out results, without retuning','Closed-loop policy: SYNTHETIC replay','Evidence and remaining limits']
        subs = ['C++ / ncnn / QNX 8.0 x86_64 -> JSONL -> Python host agent',
                'Original 52-frame calibration demo | 5 fps source | offline replay',
                '14 synthetic days / 28 trips / seed 487 | measured EAR seed',
                'Preregistered video split | test labels used only for final scoring',
                'Videos 4 + 8 | after 10 s warmup | native host ncnn / SSE2 / 1 thread',
                'All eye states, trip context, driver reply and tool effects are scripted',
                'github.com/Alpha0070000/qnx-dms-ncnn | MIT project code']
        im,d=base(titles[k],subs[k],k)
        if k==0:
            for x,title,body in [(50,'QNX PERCEPTION','RFB-320 face boxes\nPFLD 98 eye landmarks\nEAR + head motion'),(460,'HOST PROFILE','Personal blink baseline\nSynthetic trip history\nExplicit context effects'),(870,'AGENT POLICY','30 s observation\nRisk + tool simulation\nObserve / defer / escalate')]:
                d.rounded_rectangle((x,215,x+355,480),radius=15,outline=TEAL,width=2)
                text(d,(x+20,245),title,22,TEAL)
                for j,line in enumerate(body.splitlines()):text(d,(x+20,310+j*40),line,22)
            paragraph(d,(50,550),'Goal: adapt monitoring to the driver while keeping safety-related decisions deterministic. Real-time deployment remains unvalidated.',95,26)
        elif k==1:
            i=min(51,int(t*52));r=old_rows[i]
            if raw:
                frame=Image.frombytes('RGB',(320,240),raw[i*230400:(i+1)*230400],'raw','BGR')
                im.paste(frame.resize((512,384)),(50,190));d=ImageDraw.Draw(im)
                box=r['face_box'];d.rectangle((50+box[0]*1.6,190+box[1]*1.6,50+box[2]*1.6,190+box[3]*1.6),outline=TEAL,width=3)
            text(d,(620,215),f'Frame {i} | EAR {r["ear"]:.4f}',30,TEAL)
            paragraph(d,(620,280),'Original fixed threshold: 0.291. Two sampled blinks on this calibration clip.',38,26)
            paragraph(d,(620,410),'Retained old JSONL + current Agent: no preventive warning. New EAR calibration needs a longer recording.',38,26,GOLD)
            text(d,(50,610),'Public video: Andy Barbour / Pexels 5336774. Source frames shown at replay speed.',18,MUTED)
        elif k==2:
            for x,label in [(60,'Injected pattern'),(680,'Injected'),(950,'Recovered')]:text(d,(x,205),label,26,TEAL)
            for j,row in enumerate([('Day / cool / highway onset','150 min','149.84 min'),('Night advance','60 min','59.64 min'),('Hot cabin advance (>26 C)','12 min','12.84 min'),('City delay','55 min','55.92 min')]):
                for x,v in zip([60,680,950],row):text(d,(x,270+j*62),v,26)
            paragraph(d,(60,555),'Matched linear generator and learner. Recovery of these injected rules does not establish generalization to real drivers.',90,26,GOLD)
        elif k==3:
            for j,line in enumerate(['Development: original Pexels + already-seen Eyeblink8 video 1','Calibration: videos 2 + 3, first 120 s each','Held out: videos 4 + 8, first 120 s each',f'80 ms median -> 10 s P90 baseline; threshold = {params["ratio"]:.3f} x baseline','Ratio chosen by calibration event F1, committed before test inference']):text(d,(55,205+j*64),line,26,TEAL if j==3 else FG)
            paragraph(d,(55,555),'Warmup uses no labels, produces unknown states, and is excluded from every policy score. Session identities are not verified as different people.',95,22,GOLD)
        elif k==4:
            text(d,(55,205),'Blink-event comparison on the SAME held-out frames',26,TEAL)
            for y,name,a in [(280,'Original fixed 0.291',old),(390,'Calibrated relative',new)]:
                text(d,(55,y),name,30)
                text(d,(570,y),pooled(a),26,TEAL)
                text(d,(570,y+43),f'TP {a["event_tp"]} | FP {a["event_fp"]} | FN {a["event_fn"]}',22,MUTED)
            paragraph(d,(55,530),'One-to-one event IoU >= 0.1. These are blink metrics, not fatigue metrics. Native host evaluation; earlier QNX spot-check is reported separately.',95,26,GOLD)
        elif k==5:
            i=min(299,int(t*300));r=policy_rows[i]
            obs=observations[i];risk=re.search(r' risk=([\d.]+)',obs)[1]
            text(d,(55,200),f'Scripted time {r["timestamp_s"]:.1f} s | risk {risk}/100',30,TEAL)
            text(d,(55,250),'R = 100 (0.55 C + 0.25 B + 0.15 E + 0.05 M)',26)
            text(d,(55,295),'C context | B blink deviation | E closure trend | M motion decline',20,MUTED)
            recent=[l for l in decisions if float(re.search(r't=([\d.]+)s',l)[1])<=r['timestamp_s']][-7:]
            for j,line in enumerate(recent):
                text(d,(55,350+j*38),line[:108],18,GOLD if 'TOOL' in line else FG)
            text(d,(55,635),'30.0s preventive -> 31.2s closure gate. SYNTHETIC timing, not measured fatigue prediction.',20,TEAL)
        else:
            lines=['QNX 8.0 x86_64 adaptation; zero upstream ncnn source changes','Normal cleanup verified; allocator/toolchain mismatch fixed','Calibration/test separation and raw failures retained','30 s blink window fixes the tested 4 s counting artifact','Still limited: warmup, pose/light shifts, labels, sampling and emulator speed']
            for j,line in enumerate(lines):text(d,(55,215+j*65),line,26,TEAL if j==2 else FG)
            paragraph(d,(55,570),'Tools and trip history are simulated. Observed reopening does not establish intervention efficacy. Public Eyeblink8 source: blinkingmatters.com/research (GPL3).',95,22,GOLD)
        return im
    audio_cmd=[args.ffmpeg,'-v','error','-y']
    for i in range(7):audio_cmd+=['-i',str(out/f'voice-{i}.wav')]
    filters=';'.join(f'[{i}:a]apad,atrim=duration={durations[i]}[a{i}]' for i in range(7))
    filters+=';'+''.join(f'[a{i}]' for i in range(7))+'concat=n=7:v=0:a=1[a]'
    subprocess.run(audio_cmd+['-filter_complex',filters,'-map','[a]',str(out/'narration.wav')],check=True)
    proc=subprocess.Popen([args.ffmpeg,'-v','error','-y','-f','rawvideo','-pixel_format','rgb24',
        '-video_size','1280x720','-framerate','10','-i','-','-i',str(out/'narration.wav'),
        '-c:v','libx264','-preset','fast','-crf','22','-pix_fmt','yuv420p','-c:a','aac','-shortest',
        '-movflags','+faststart',str(out/'guardian-agent-demo-v2.mp4')],stdin=subprocess.PIPE)
    for k,duration in enumerate(durations):
        for n in range(round(duration*10)):
            im=render(k,n/max(1,round(duration*10)-1))
            if n==round(duration*5):im.save(out/f'scene-{k}.png')
            proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait():raise RuntimeError('FFmpeg failed')
    dump=dict(duration_s=sum(durations),segments=durations,voice='Microsoft Zira Desktop (synthetic narration)')
    (out/'video_metadata.json').write_text(json.dumps(dump,indent=2)+'\n')
    (out/'narration.txt').write_text('\n\n'.join(narration)+'\n',encoding='utf-8')
    print(json.dumps(dump,indent=2))


if __name__ == '__main__':
    main()
