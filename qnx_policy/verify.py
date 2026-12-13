"""Reference oracle from the unchanged Python policy. Uses retained/synthetic events only."""
import argparse
import contextlib
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import random
import subprocess
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent'))
import dms_agent as ref
from driver_profile import Context

FEATURES=['onset_min','context','blink_bpm','blink_deviation','closure_ratio','closure_trend','head_decline','precursor_score','score']

def reference(frames,profile,context,reply,window,driven=100.):
    results=[]
    original_update,original_log=ref.PerceptionWindow.update,ref.log
    state='monitoring'
    pending=[]
    def update(self,frame,*args):
        risk=original_update(self,frame,*args)
        results.append(dict(frame=frame.index,timestamp_s=frame.ts,features=[getattr(risk,k) for k in FEATURES]+[self.closed_s,self.open_s],before=state,after=state,actions=list(pending)))
        pending.clear()
        return risk
    def log(frame,message):
        nonlocal state
        action=None
        if message.startswith('Simulation:'): action='cooling'
        elif message.startswith('First sustained'): action='first_severe'
        elif message.startswith('MONITORING -> PREVENTIVE'): action='preventive';state='preventive'
        elif message.startswith('TOOL '): action=message.split()[1]
        elif message.startswith('DRIVER '): action='driver_reply'
        elif message.startswith('ESCALATION DEFERRED'): action='deferred'
        elif message.startswith('RESUME ESCALATION'): action='resume'
        elif ' -> STRONG:' in message: state='strong'
        elif ' -> MONITORING:' in message: action='recovery';state='monitoring'
        if action:
            if not results or results[-1]['frame']!=frame.index:
                pending.append(action)
                return
            results[-1]['actions'].append(action)
        results[-1]['after']=state
    ref.PerceptionWindow.update,ref.log=update,log
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            summary=ref.replay(iter(frames),profile,initial_context=context,initial_driven_min=driven,scripted_reply_at_s=reply,blink_window_s=window)
    finally:ref.PerceptionWindow.update,ref.log=original_update,original_log
    return results,summary

def prepare(out):
    out.mkdir(parents=True,exist_ok=True)
    profile=json.loads((ROOT/'agent/driver_profile.json').read_text())
    measured=list(ref.read_frames(ROOT/'agent/demo_events.jsonl'))
    synthetic=list(ref.read_frames(ROOT/'demo/evidence-v3/policy/policy_demo_events.jsonl'))
    # Deterministic synthetic fault/boundary cases, no media or independent test input.
    rng=random.Random(487)
    edge=[];ts=0;count=0
    for i in range(900):
        ts+=rng.choice([.1,.2,.3,.5,.7])
        eye=rng.choice(['open','open','closed','unknown'])
        count+=int(i%11==0)
        edge.append(ref.Frame(i,ts,eye,None if eye=='unknown' else .3,count,None if i%9==0 else rng.random()*3))
    cases=[('measured52',measured,ref.INITIAL_CONTEXT,6.,30.),
           ('synthetic300',synthetic,ref.INITIAL_CONTEXT,30.8,30.),
           ('legacy300',synthetic,ref.INITIAL_CONTEXT,6.,4.),
           ('gaps_unknown',edge,ref.INITIAL_CONTEXT,6.,30.),
           ('day_city',synthetic,Context(ref.DEPARTURE.replace(hour=10),'city',24.,'day'),30.8,30.),
           ('unknown300',[replace(f,eye='unknown',ear=None) for f in synthetic],ref.INITIAL_CONTEXT,30.8,30.)]
    cases += [('night_city',synthetic,Context(ref.DEPARTURE,'city',27.,'night'),30.8,30.),
              ('day_hot',synthetic,Context(ref.DEPARTURE.replace(hour=10),'highway',27.,'day'),30.8,30.),
              ('threshold_edge',synthetic,ref.INITIAL_CONTEXT,30.8,30.)]
    manifest=[]
    for name,frames,context,reply,window in cases:
        advances=profile['context_advance_min']
        night,hot,city=context.factors()
        driven=100.
        if name=='threshold_edge':
            from driver_profile import predicted_onset
            driven=predicted_onset(profile,context)+60*(40/55-.5)-.5
        header=['DMS_POLICY_V1',profile['baseline_fatigue_onset_min'],profile['blink_baseline_bpm'],advances['night_or_dark'],advances['hot_cabin'],advances['city'],profile['hot_above_c'],context.cabin_c,driven,int(night),int(city),reply,window]
        def real(v):return 'd'+struct.pack('>d',float(v)).hex()
        text=' '.join(str(v) if i in (0,9,10) else real(v) for i,v in enumerate(header))+'\n'+''.join(f'{f.index} {real(f.ts)} {dict(open=0,closed=1,unknown=2)[f.eye]} {f.blink_count} {real(f.head_move if f.head_move is not None else -1)}\n' for f in frames)
        (out/(name+'.tsv')).write_text(text,encoding='utf-8',newline='\n')
        expected,summary=reference(frames,profile,context,reply,window,driven)
        (out/(name+'.expected.jsonl')).write_text(''.join(json.dumps(r,separators=(',',':'))+'\n' for r in expected),encoding='utf-8',newline='\n')
        (out/(name+'.reference.txt')).write_text(summary+'\n',encoding='utf-8')
        manifest.append(dict(name=name,frames=len(frames),scope='retained measured QNX fixture' if name=='measured52' else 'synthetic policy case',input_sha256=hashlib.sha256(text.encode()).hexdigest()))
    (out/'cases.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest

def compare(out,suffix,case_name=None):
    summary=[]
    for case in json.loads((out/'cases.json').read_text()):
        if case_name and case['name']!=case_name:continue
        name=case['name'];expected=[json.loads(s) for s in (out/(name+'.expected.jsonl')).read_text().splitlines()]
        actual=[json.loads(s) for s in (out/(name+suffix+'.jsonl')).read_text().splitlines()]
        assert len(expected)==len(actual)==case['frames'],name
        max_error=0.
        for a,b in zip(actual,expected):
            assert len(a['features'])==len(b['features'])==11,(name,'feature count')
            assert abs(a['timestamp_s']-b['timestamp_s'])<=1e-12,(name,'timestamp')
            for k in ('frame','before','after','actions'):
                assert a[k]==b[k],(name,a['frame'],k,a[k],b[k])
            for k,(x,y) in enumerate(zip(a['features'],b['features'])):
                if x is None or y is None:assert x is y,(name,a['frame'],k,x,y)
                else:
                    error=abs(x-y);max_error=max(max_error,error)
                    assert error<=1e-9,(name,a['frame'],FEATURES[k] if k<9 else k,x,y)
        summary.append(dict(case=name,frames=len(actual),max_absolute_feature_error=max_error,states_actions_exact=True))
    assert summary,'No comparison cases selected'
    (out/('comparison'+suffix+'.json')).write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--executable',type=Path);p.add_argument('--compare',action='store_true');p.add_argument('--suffix',default='.host');p.add_argument('--case');a=p.parse_args()
    if not a.compare:
        cases=prepare(a.out)
        if a.executable:
            for c in cases:subprocess.run([str(a.executable.resolve()),str(a.out/(c['name']+'.tsv')),str(a.out/(c['name']+a.suffix+'.jsonl'))],check=True)
            compare(a.out,a.suffix)
        else: print('Prepared',sum(c['frames'] for c in cases),'frames in',len(cases),'retained/synthetic cases')
    else:compare(a.out,a.suffix,a.case)
