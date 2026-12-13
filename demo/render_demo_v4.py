"""Render the reviewed QNX-local policy demo. Presentation only; no test media/model access."""
import argparse,hashlib,json,math,re,subprocess,textwrap,wave
from pathlib import Path
from PIL import Image,ImageDraw
from render_demo_v3 import text,paragraph,FONTS,MONO,BG,FG,MUTED,TEAL,GOLD

ROOT=Path(__file__).resolve().parents[1]
NARRATION=[
 'Guardian Agent now runs perception and a deterministic intervention policy inside QNX eight. Native messages connect the processes. Python on the host still trains a synthetic profile, whose parameters are imported. Measured integration and simulated behavior are labeled throughout.',
 'The unchanged QNX perception executable processes fifty two original public video frames. A local pipe adapter sends its events to the QNX policy service. Both programs return normally. Perception emits events after batch inference, so this is offline integration. The guest uses QEMU T C G software emulation.',
 'Measured eye aspect ratio is shown with estimated eye state and signal availability. These retained host quality examples distinguish available, low, and unknown signals. They do not guarantee correct eye classification. Blink counts remain experimental; the perception algorithm and threshold are unchanged.',
 'We reviewed and merged the native policy after fixing input aliasing, malformed end of file, floating point operation order, overflow checks, and a deployment readiness race. Nine cases, totaling three thousand fifty two frames, match Python states and actions. Ninety five regression tests and twenty five protocol and lifecycle assertions pass. Slog two records the service behavior.',
 'The full frame R G B calibration remains a negative result. Tracking precision is only twenty two point seven five percent, below the fifty percent stop gate, with lower recall. Counting optimization remains stopped. The new independent holdout remains unused. Migrating the policy does not improve detection accuracy.',
 'This replay runs in the QNX service on a fully synthetic sixty second fixture. At thirty seconds it requests a reminder, rest stop lookup, and cooling. The scripted reply defers escalation. Worsening closure restores a strong warning; reopening permits recovery. Every tool effect is simulated. These timings validate policy behavior, not fatigue prediction or intervention benefit.',
 'The public repository includes the merged review, raw guest logs, exact comparisons, and build commands. Profile training remains on the host. This prototype does not establish live camera throughput, hardware deadlines, reliable fatigue detection, or a vehicle privacy guarantee. No L L M is used.'
]
TITLES=['QNX-local policy, explicit evidence','Actual QNX perception → local policy','EAR trend and signal-quality display','Reviewed native IPC and policy parity','Blink reliability remains a negative result','QNX policy on a SYNTHETIC fixture','Measured integration, documented limits']
SUBS=['Target policy execution | imported synthetic profile | simulated tools',
      'Verbatim guest output, condensed | source playback slowed for readability',
      'Retained measured telemetry | host visualization and calibration quality examples',
      'QNX 8.0 x86_64 / QEMU TCG | no hardware timing or deadline claim',
      '38 calibration clips / 13,452 frames / 153 valid target blinks',
      'Actual target policy execution | every input, reply and tool effect scripted',
      'Personal project | public or synthetic inputs | MIT project code']

def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--raw-bgr',type=Path,required=True);a=p.parse_args()
    out=a.output_dir.resolve();out.mkdir(parents=True,exist_ok=True);e=ROOT/'qnx_policy/review-evidence'
    audit=json.loads((e/'audit.json').read_text());assert audit['frames_per_path']==3052 and audit['regression_tests']==95
    original=ROOT/'demo/evidence-v3';raw=a.raw_bgr.read_bytes();meta=json.loads((original/'qnx-fresh-metadata.json').read_text())
    assert len(raw)==52*320*240*3 and hashlib.sha256(raw).hexdigest()==meta['assets_sha256']['dms-sequence-validation/frames.bgr']
    rows=[json.loads(s) for s in (original/'qnx-fresh-events.jsonl').read_text().splitlines()]
    native=[json.loads(s) for s in (e/'synthetic300.ipc.jsonl').read_text().splitlines()]
    log=(e/'guest-perception-fifo.txt').read_text();fault=(e/'guest-ipc.txt').read_text()
    assert 'frames = 52' in log and 'native IPC frames=52 normal_exit=0' in log
    assert 'fault_checks_complete normal_exit=0' in fault
    examples=json.loads((original/'quality-examples.json').read_text())
    stats=json.loads((ROOT/'evaluation/results/tracking/analysis.json').read_text())['splits']
    largest=stats['inference']['policies']['cnn']['pooled'];tracked=stats['inference_tracked']['policies']['cnn']['pooled']
    (out/'segments.json').write_text(json.dumps([{'narration':s} for s in NARRATION]),encoding='utf-8')
    subprocess.run(['powershell.exe','-NoProfile','-File',str(ROOT/'demo/narrate.ps1'),'-SegmentsJson',str(out/'segments.json'),'-OutputDirectory',str(out)],check=True)
    durations=[]
    for i,minimum in enumerate([18,24,22,32,22,28,20]):
        with wave.open(str(out/f'voice-{i}.wav')) as w:durations.append(math.ceil(max(minimum,w.getnframes()/w.getframerate()+.6)*10)/10)
    assert sum(durations)<=179, durations
    def render(k,t):
        im=Image.new('RGB',(1280,720),BG);d=ImageDraw.Draw(im)
        text(d,(46,22),'GUARDIAN AGENT / QNX 8.0 / REVIEWED UPDATE',18,TEAL)
        text(d,(46,62),TITLES[k],36);text(d,(46,118),SUBS[k],20,MUTED)
        d.line((46,157,1234,157),fill='#344355')
        text(d,(46,683),'Offline prototype | measured / synthetic boundaries labeled | no LLM',16,MUTED);text(d,(1180,683),f'{k+1}/7',16,MUTED)
        if k==0:
            boxes=[(48,'QNX PERCEPTION',['C++ / ncnn','RFB-320 + PFLD 98','Original recorded input','Batch output → local FIFO'],TEAL),
                   (462,'QNX POLICY SERVICE',['C++ risk + state machine','Native message passing','Fault handling + slog2','Simulated tool requests'],TEAL),
                   (876,'HOST PROFILE',['Python reference / trainer','14 synthetic days / 28 trips','Measured EAR seed','Parameters imported to QNX'],GOLD)]
            for x,title,lines,color in boxes:
                d.rounded_rectangle((x,218,x+355,476),radius=14,outline=color,width=2);text(d,(x+14,238),title,24,color)
                for j,s in enumerate(lines):text(d,(x+14,295+j*36),s,20)
            paragraph(d,(50,535),'Native target decisions are verified. Profile learning and vehicle-resident deployment remain separate work.',88,26,GOLD)
        elif k==1:
            quotes=['frames = 52','valid_ear_frames = 52','ear_threshold = 0.291000','exit_status=0','native IPC frames=52 normal_exit=0 policy_runs_in=QNX_service tools=simulated']
            assert all(q in log for q in quotes)
            y=205
            for q in quotes:
                for line in textwrap.wrap(q,63):d.text((55,y),line,font=MONO,fill=TEAL);y+=30
            paragraph(d,(55,462),'Original executable → target FIFO adapter → native messages → target policy. Batch inference finishes before events are emitted.',57,24,GOLD)
            i=min(51,int(t*52));r=rows[i];img=Image.frombytes('RGB',(320,240),raw[i*230400:(i+1)*230400],'raw','BGR').resize((352,264));im.paste(img,(865,203));d=ImageDraw.Draw(im)
            if r['face_box']:
                x1,y1,x2,y2=r['face_box'];d.rectangle((865+x1*1.1,203+y1*1.1,865+x2*1.1,203+y2*1.1),outline=TEAL,width=3)
            text(d,(865,495),f'Recorded frame {i} / 51',22);text(d,(865,535),'QEMU TCG / scalar-SSE2',20,GOLD);text(d,(865,572),'Verbatim SSH evidence',20,MUTED)
        elif k==2:
            i=min(51,int(t*52));r=rows[i];text(d,(55,190),f'Retained QNX frame {i} | EAR {r["ear"]:.4f} | estimated {r["eye_state"]}',26,TEAL)
            x0,y0,w,h=70,285,1100,220;d.rectangle((x0,y0,x0+w,y0+h),outline=MUTED)
            pts=[(x0+j*w/51,y0+h-(row['ear']-.26)/.08*h) for j,row in enumerate(rows)]
            d.line(pts[:i+1],fill=TEAL,width=3);x,y=pts[i];d.ellipse((x-5,y-5,x+5,y+5),fill=GOLD)
            text(d,(70,245),'EAR trend (source time, not emulator processing speed)',22,MUTED)
            for j,q in enumerate(['ok','low','unknown']):
                example=examples[q];sample=example['row'];assert sample['quality']==q
                clip=example['source'].replace('\\','/').split('/')[-1].split('.')[0]
                text(d,(70+j*365,530),f'Quality: {q}',26,TEAL if q=='ok' else GOLD)
                text(d,(70+j*365,568),f'Calibration clip {clip} / frame {sample["frame"]}',18,MUTED)
            text(d,(70,608),'Signal availability does not certify eye-state accuracy.',22,MUTED)
            text(d,(70,644),'Same-clip threshold 0.291. Blink count is experimental.',20,GOLD)
        elif k==3:
            lines=['9 cases / 3,052 frames per path: states + ordered actions match Python','Maximum numeric difference: 7.1e-15 (tolerance 1e-9)','95 host regression tests pass; 25 target protocol/lifecycle assertions pass','SEND / REPLY timeout, stale input, disconnect, death, restart checked','SCHED_FIFO assigned priority 11; effective priority may inherit','slog2 lifecycle/action records retrieved from the actual guest']
            for j,s in enumerate(lines):text(d,(55,202+j*53),s,24,TEAL if j<3 else FG)
            quote='PASS service_restart_clears_warmup';assert quote in fault
            text(d,(55,548),quote,22,GOLD)
            paragraph(d,(55,596),'Review fixes: input aliasing, malformed EOF, arithmetic order, overflow and stale readiness logs. This is prototype integration evidence.',104,20,MUTED)
        elif k==4:
            for y,label,v in [(225,'Largest face',largest),(330,'IoU tracking',tracked)]:
                text(d,(60,y),label,26);text(d,(420,y),f'P {v["precision"]:.2%}   R {v["recall"]:.2%}   F1 {v["f1"]:.2%}',26,TEAL)
                text(d,(420,y+40),f'TP {v["tp"]} / FP {v["fp"]} / FN {v["fn"]}',22,MUTED)
            paragraph(d,(60,466),'Both tracked CNN and relative EAR fail the 50% precision gate. Counting optimization stopped. These are host calibration results.',88,26,GOLD)
            text(d,(60,606),'New 32-clip independent RGB holdout remains unused.',24,MUTED)
        elif k==5:
            i=min(299,int(t*300));r=native[i];text(d,(55,192),f'QNX policy | SYNTHETIC source time {r["timestamp_s"]:.1f}s | risk {r["features"][8]:.2f}',30,TEAL)
            text(d,(55,250),'R = 100 (0.55 C + 0.25 B + 0.15 E + 0.05 M)',26)
            recent=[]
            for q in native[:i+1]:
                for action in q['actions']:recent.append(f't={q["timestamp_s"]:.1f}s frame={q["frame"]}  {action}')
            for j,s in enumerate(recent[-7:]):text(d,(55,312+j*36),s,24,GOLD)
            text(d,(55,604),'All inputs, context, driver reply and tool effects are scripted/simulated.',22,MUTED)
            text(d,(55,641),'No measured real-driver warning lead or intervention benefit.',22,GOLD)
        else:
            for j,s in enumerate(['QNX-local policy and native IPC verified; original perception unchanged','Profile training remains host-side; imported history is synthetic','FIFO adapter preserves offline batch behavior','No reliable fatigue detection, hardware deadlines or privacy guarantee','Source, full review, raw logs and reproduction commands are public']):text(d,(55,216+j*68),s,24,TEAL if j==0 else FG)
            text(d,(55,596),'github.com/Alpha0070000/qnx-dms-ncnn',30,TEAL)
        return im
    cmd=['ffmpeg','-v','error','-y']
    for i in range(7):cmd+=['-i',str(out/f'voice-{i}.wav')]
    filters=';'.join(f'[{i}:a]apad,atrim=duration={durations[i]}[a{i}]' for i in range(7))+';'+''.join(f'[a{i}]' for i in range(7))+'concat=n=7:v=0:a=1[a]'
    subprocess.run(cmd+['-filter_complex',filters,'-map','[a]',str(out/'narration.wav')],check=True)
    video=out/'guardian-agent-demo-v4.mp4'
    proc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1280x720','-framerate','10','-i','-','-i',str(out/'narration.wav'),'-c:v','libx264','-preset','fast','-crf','21','-pix_fmt','yuv420p','-c:a','aac','-shortest','-movflags','+faststart',str(video)],stdin=subprocess.PIPE)
    elapsed=0;chapters=[]
    for k,duration in enumerate(durations):
        chapters.append(f'{int(elapsed)//60:02d}:{int(elapsed)%60:02d} {TITLES[k]}')
        for n in range(round(duration*10)):
            img=render(k,n/max(1,round(duration*10)-1))
            if n==round(duration*5):img.save(out/f'scene-{k}.png')
            proc.stdin.write(img.tobytes())
        elapsed+=duration
    proc.stdin.close();assert proc.wait()==0
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_format','-of','json',str(video)]));duration=float(probe['format']['duration']);assert duration<=180
    metadata={'duration_s':duration,'sha256':hashlib.sha256(video.read_bytes()).hexdigest(),'voice':'Microsoft Zira Desktop synthetic English','scope':'Actual QNX batch perception/policy IPC with retained EAR visualization and explicitly synthetic policy inputs/tools','segments':durations}
    (out/'video_metadata.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8');(out/'narration.txt').write_text('\n\n'.join(NARRATION)+'\n',encoding='utf-8');(out/'chapters.txt').write_text('\n'.join(chapters)+'\n',encoding='utf-8')
    print(json.dumps(metadata,indent=2))
if __name__=='__main__':main()
