"""Create a <=180s English video from a fresh QNX run and retained results.

Presentation only. Never loads model weights, test images or test annotations.
Requires Pillow, FFmpeg and Windows Microsoft Zira Desktop.
"""
import argparse
import hashlib
import json
import math
import re
import subprocess
import textwrap
import wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent'))
from eye_presentation import present

BG,FG,MUTED,TEAL,GOLD='#0b1523','#ecf1f5','#a8b6c7','#62dfc4','#ffba69'
FONTS={n:ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',n) for n in [16,18,20,22,24,26,30,36,42]}
MONO=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',20)

NARRATION=[
    'Guardian Agent connects perception on QNX eight to a personalized Python policy on the host. We distinguish measured telemetry, synthetic history, and simulated interventions. This offline prototype does not establish real world fatigue prediction.',
    'Here is a fresh run inside QNX eight, x eighty six sixty four. The existing pipeline processes the original fifty two public video frames and returns normally. We show condensed, verbatim S S H output, with the full command and log linked. This run uses QEMU T C G software emulation and scalar inference.',
    'The unchanged host presentation shows measured eye aspect ratio, an estimated eye state, and signal quality. Quality describes signal availability. Eye state accuracy remains unvalidated. These examples are retained host calibration outputs. Missing localization becomes unknown; incomplete paired eye signals become low. Blink counts remain experimental.',
    'Fourteen synthetic days and twenty eight trips produce a personal profile, seeded with measured QNX eye aspect ratio. It recovers injected night, heat, and road effects. Matching linear generation and learning demonstrates this synthetic mechanism. Real driver accuracy requires validation.',
    'Thirty eight calibration clips contained one hundred fifty three valid target blinks. Tracking removed false positives but lost true positives. C N N precision stayed below the fifty percent stop gate. We stopped counting optimization. These are calibration results; the new independent R G B holdout remains unused.',
    'This sixty second replay is entirely synthetic. After thirty seconds, the policy calls a reminder, simulated rest stop lookup, and cooling. A scripted reply defers escalation. Longer closure restores a strong warning. Reopening allows a downgrade, but proves no intervention benefit. Reports use deterministic templates.',
    'The public M I T repository contains our QNX adaptation, fresh runtime log, presentation code, negative results, and reproduction commands. This personal project uses public or synthetic inputs. Reliable fatigue detection and hardware performance still need validation.'
]
TITLES=['Personalized monitoring, explicit evidence','Fresh execution inside QNX 8.0','EAR trend and explicit signal quality','A profile learned from synthetic history','Latest RGB calibration failed the stop gate','Closed-loop policy — SYNTHETIC replay','Working integration, documented limits']
SUBS=['QNX guest + Python host | measured and synthetic inputs labeled',
      'Verbatim guest SSH output, condensed | original calibration clip rerun',
      'Host presentation on fresh QNX JSONL | state estimates and signal availability',
      '14 synthetic days / 28 trips / seed 487 | measured open-eye EAR seed',
      '38 calibration clips / 13,452 frames / 153 valid target blinks',
      'All eye states, context, driver reply and tool effects are scripted',
      'github.com/Alpha0070000/qnx-dms-ncnn | MIT project code']

def text(d,xy,value,size=22,color=FG):
    d.text(xy,str(value),font=FONTS[size],fill=color)

def paragraph(d,xy,value,width=85,size=22,color=FG):
    for j,line in enumerate(textwrap.wrap(value,width)):
        text(d,(xy[0],xy[1]+j*(size+9)),line,size,color)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--evidence-dir',required=True,type=Path)
    p.add_argument('--output-dir',required=True,type=Path)
    p.add_argument('--raw-bgr',required=True,type=Path,help='Original 52-frame public calibration clip only')
    args=p.parse_args();e=args.evidence_dir;out=args.output_dir.resolve();out.mkdir(parents=True,exist_ok=True)
    raw=args.raw_bgr.read_bytes()
    metadata=json.loads((e/'qnx-fresh-metadata.json').read_text())
    assert metadata['frames']==52 and len(raw)==52*320*240*3
    assert hashlib.sha256(raw).hexdigest()==metadata['assets_sha256']['dms-sequence-validation/frames.bgr']
    assert all(c['exit_status']==0 for c in metadata['commands'])
    rows=[present(json.loads(s)) for s in (e/'qnx-fresh-events.jsonl').read_text().splitlines()]
    assert len(rows)==52
    transcript=(e/'qnx-fresh-transcript.txt').read_text()
    uname=next(s for s in transcript.splitlines() if s.startswith('QNX '))
    excerpt=[s for s in transcript.splitlines() if re.match(r'^(frames =|fps =|valid_ear_frames =|blink_count =|closed_frames =|closed_time_s =)',s)]
    analysis=json.loads((ROOT/'evaluation/results/tracking/analysis.json').read_text())
    a=analysis['splits']['inference']['policies']['cnn']['pooled'];b=analysis['splits']['inference_tracked']['policies']['cnn']['pooled']
    examples=json.loads((e/'quality-examples.json').read_text())
    policy=[json.loads(s) for s in (e/'policy/policy_demo_events.jsonl').read_text().splitlines()]
    policy_log=(e/'policy/policy_demo_transcript.txt').read_text()
    obs=[s for s in policy_log.splitlines() if '] OBS ' in s]
    decisions=[s for s in policy_log.splitlines() if any(k in s for k in ['TOOL ','DRIVER ','DEFERRED','RESUME ESCALATION',' -> MONITORING'])]
    assert len(policy)==len(obs)==300
    (out/'segments.json').write_text(json.dumps([{'narration':s} for s in NARRATION],indent=2)+'\n',encoding='utf-8')
    subprocess.run(['powershell.exe','-NoProfile','-File',str(ROOT/'demo/narrate.ps1'),'-SegmentsJson',str(out/'segments.json'),'-OutputDirectory',str(out)],check=True)
    minimum=[14,25,24,20,25,30,18];durations=[]
    for i in range(7):
        with wave.open(str(out/f'voice-{i}.wav')) as w:
            durations.append(math.ceil(max(minimum[i],w.getnframes()/w.getframerate()+1.0)*10)/10)
    if sum(durations)>179:raise ValueError(f'Video would exceed duration budget: {sum(durations)}')
    def render(k,t):
        im=Image.new('RGB',(1280,720),BG);d=ImageDraw.Draw(im)
        text(d,(46,22),'GUARDIAN AGENT  /  QNX 8.0',18,TEAL)
        text(d,(46,60),TITLES[k],36)
        text(d,(46,115),SUBS[k],20,MUTED);d.line((46,155,1234,155),fill='#344355')
        text(d,(46,683),'Offline prototype | personal project | public / synthetic inputs | no LLM',16,MUTED)
        text(d,(1185,683),f'{k+1}/7',16,MUTED)
        if k==0:
            for x,title,lines,color in [(48,'QNX GUEST',['C++ / ncnn','RFB-320 + PFLD 98','Measured EAR + motion','Recorded frames → JSONL'],TEAL),(462,'HOST PROFILE',['Python, local files','Synthetic trip history','Measured EAR baseline','Personal context effects'],GOLD),(876,'HOST POLICY',['Explicit risk formula','EAR + quality display','Simulated interventions','Fixed-template report'],TEAL)]:
                d.rounded_rectangle((x,210,x+355,470),radius=14,outline=color,width=2)
                text(d,(x+16,230),title,24,color)
                for j,s in enumerate(lines):text(d,(x+16,290+j*36),s,20)
            paragraph(d,(50,530),'Goal: personalized fatigue monitoring. This version establishes integration and policy mechanisms. Real-driver fatigue prediction remains unvalidated.',90,26,GOLD)
        elif k==1:
            d.rounded_rectangle((46,190,820,602),radius=12,fill='#111e2e',outline='#344355')
            quotes=['$ uname -a',uname,'','[Existing QNX dms_pipeline, original 52-frame clip]']+excerpt+['guest_exit_status = 0','52 JSONL rows retrieved and checked.']
            for j,s in enumerate(quotes[:14]):
                d.text((62,208+j*27),s,font=MONO,fill=TEAL if 'exit_status' in s else FG)
            i=min(51,int(t*52));r=rows[i]
            image=Image.frombytes('RGB',(320,240),raw[i*230400:(i+1)*230400],'raw','BGR').resize((352,264))
            im.paste(image,(860,205));d=ImageDraw.Draw(im)
            if r['face_box']:
                x1,y1,x2,y2=r['face_box'];d.rectangle((860+x1*1.1,205+y1*1.1,860+x2*1.1,205+y2*1.1),outline=TEAL,width=3)
            text(d,(860,490),'ORIGINAL PUBLIC CLIP',18,GOLD)
            text(d,(860,526),'52 frames / 5 fps',22)
            text(d,(860,563),'Slowed source-time replay',18,MUTED)
            text(d,(48,620),'Environment: QEMU TCG software emulation + scalar/SSE2 ncnn, one thread.',22,GOLD)
            text(d,(48,653),'Full guest command/output linked. Footage: Andy Barbour / Pexels 5336774.',18,MUTED)
        elif k==2:
            i=min(51,int(t*52));r=rows[i];plot=(60,240,800,520)
            d.rectangle(plot,outline='#53677d');values=[s['ear_trend'] for s in rows]
            for tick in [.22,.26,.30,.34]:
                y=520-(tick-.20)/.16*280;d.line((60,y,800,y),fill='#283a50');text(d,(60,y-24),f'{tick:.2f}',16,MUTED)
            points=[(60+j/51*740,520-(v-.20)/.16*280) for j,v in enumerate(values[:i+1]) if v is not None]
            if len(points)>1:d.line(points,fill=TEAL,width=3)
            if points:x,y=points[-1];d.ellipse((x-5,y-5,x+5,y+5),fill=GOLD)
            text(d,(60,194),'Measured QNX EAR, raw fallback for this legacy clip',22,TEAL)
            text(d,(60,542),'Source time 0–10.2 seconds; replay slowed for readability',20,MUTED)
            text(d,(850,200),f'Frame {i} / 51',26)
            text(d,(850,246),f'EAR trend  {r["ear_trend"]:.4f}',26,TEAL)
            text(d,(850,290),f'State estimate  {r["ear_state"]}',22)
            text(d,(850,330),f'Quality  {r["quality"]}',26,TEAL)
            text(d,(850,398),'HOST CALIBRATION EXAMPLES',18,GOLD)
            for j,key in enumerate(['ok','low','unknown']):
                v=examples[key];sid=Path(v['source'].replace('\\','/')).stem
                text(d,(850,436+j*38),f'{key}: clip {sid}, frame {v["row"]["frame"]}',20,MUTED)
            paragraph(d,(60,602),'Quality reports signal availability. A valid crop can still produce a wrong eye-state estimate.',105,22,GOLD)
        elif k==3:
            for x,s in [(60,'Injected personal pattern'),(710,'Injected'),(960,'Recovered')]:text(d,(x,195),s,24,TEAL)
            for j,row in enumerate([('Day / cool / highway onset','150 min','149.84 min'),('Night advances onset','60 min','59.64 min'),('Cabin >26°C advances onset','12 min','12.84 min'),('City roads delay onset','55 min','55.92 min')]):
                for x,value in zip([60,710,960],row):text(d,(x,255+j*60),value,26)
            text(d,(60,520),'Open-eye EAR seed 0.308301 came from measured QNX output.',24,TEAL)
            paragraph(d,(60,580),'Generator and learner share a linear structure. Recovery of injected rules demonstrates this synthetic mechanism. Real-driver accuracy remains unvalidated.',95,24,GOLD)
        elif k==4:
            text(d,(60,193),'CNN blink-event detector — same calibration clips',26,TEAL)
            for y,label,v in [(258,'Largest face',a),(348,'IoU tracking',b)]:
                text(d,(60,y),label,26)
                text(d,(460,y),f'P {v["precision"]:.2%}   R {v["recall"]:.2%}   F1 {v["f1"]:.2%}',26,TEAL)
                text(d,(460,y+37),f'TP {v["tp"]} / FP {v["fp"]} / FN {v["fn"]}',20,MUTED)
            text(d,(60,454),'Stop gate: precision ≥50%. Tracked CNN and relative EAR both failed.',24,GOLD)
            text(d,(60,506),'Target-face coverage also fell from 76.05% to 65.62%.',24)
            text(d,(60,551),'Counting optimization stopped. No reliable blink-detection claim.',26,GOLD)
            text(d,(60,608),'Host calibration only. The new 32-clip independent RGB holdout remains unused.',22,MUTED)
        elif k==5:
            i=min(299,int(t*300));r=policy[i];risk=re.search(r' risk=([\d.]+)',obs[i])[1]
            text(d,(55,190),f'Synthetic source time {r["timestamp_s"]:.1f}s  |  risk {risk}/100',30,TEAL)
            text(d,(55,240),'R = 100 (0.55 C + 0.25 B + 0.15 E + 0.05 M)',26)
            text(d,(55,284),'Context | personal blink deviation | closure trend | head-motion decline',20,MUTED)
            recent=[s for s in decisions if float(re.search(r't=([\d.]+)s',s)[1])<=r['timestamp_s']][-5:]
            lines=[]
            for s in recent:lines+=textwrap.wrap(s,112)
            for j,line in enumerate(lines[-10:]):text(d,(55,335+j*26),line,18,GOLD if 'TOOL' in line else FG)
            text(d,(55,614),'60-second scripted fixture shown in condensed playback. Reports are deterministic.',20,TEAL)
            text(d,(55,648),'Observed reopening in the replay does not establish intervention efficacy.',20,GOLD)
        else:
            items=['QNX x86_64 adaptation; no upstream ncnn source changes','Fresh 52-frame guest replay returns code 0','EAR trend + quality flags; blink counting remains experimental','Synthetic histories, context, driver replies and tool effects labeled','No real-world fatigue or real-hardware performance claim']
            for j,s in enumerate(items):text(d,(55,208+j*66),s,24,TEAL if j in [1,2] else FG)
            text(d,(55,570),'Source, runtime log, results and reproduction commands',26,GOLD)
            text(d,(55,616),'github.com/Alpha0070000/qnx-dms-ncnn',30,TEAL)
        return im
    audio=['ffmpeg','-v','error','-y']
    for i in range(7):audio+=['-i',str(out/f'voice-{i}.wav')]
    filters=';'.join(f'[{i}:a]apad,atrim=duration={durations[i]}[a{i}]' for i in range(7))+';'+''.join(f'[a{i}]' for i in range(7))+'concat=n=7:v=0:a=1[a]'
    subprocess.run(audio+['-filter_complex',filters,'-map','[a]',str(out/'narration.wav')],check=True)
    video=out/'guardian-agent-demo-v3.mp4'
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1280x720','-framerate','10','-i','-','-i',str(out/'narration.wav'),'-c:v','libx264','-preset','fast','-crf','21','-pix_fmt','yuv420p','-c:a','aac','-shortest','-movflags','+faststart',str(video)],stdin=subprocess.PIPE)
    elapsed=0;chapters=[];subtitles=[]
    for k,duration in enumerate(durations):
        chapters.append(f'{int(elapsed)//60:02d}:{int(elapsed)%60:02d} {TITLES[k]}')
        subtitles.append({'start':elapsed,'end':elapsed+duration,'text':NARRATION[k]})
        for n in range(round(duration*10)):
            im=render(k,n/max(1,round(duration*10)-1))
            if n==round(duration*5):im.save(out/f'scene-{k}.png')
            proc.stdin.write(im.tobytes())
        elapsed+=duration
    proc.stdin.close()
    if proc.wait():raise RuntimeError('Video encoder failed')
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(video)]))
    actual=float(probe['format']['duration']);assert actual<=180
    result={'duration_s':actual,'segments':durations,'voice':'Microsoft Zira Desktop, synthetic English narration','video_sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'scope':'Fresh QNX guest replay plus labeled synthetic policy and retained host calibration results; no independent material accessed'}
    (out/'video_metadata.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    (out/'narration.txt').write_text('\n\n'.join(NARRATION)+'\n',encoding='utf-8')
    (out/'chapters.txt').write_text('\n'.join(chapters)+'\n',encoding='utf-8')
    def stamp(t):
        ms=round(t*1000);return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'
    (out/'captions.srt').write_text('\n\n'.join(f'{i+1}\n{stamp(s["start"])} --> {stamp(s["end"])}\n{s["text"]}' for i,s in enumerate(subtitles))+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
