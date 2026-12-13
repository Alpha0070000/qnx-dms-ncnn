"""Calibration-only sequence selection, freeze, then one new RGB holdout score."""

from rgb_protocol import registered_ids,require_frozen

import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent'))
from eye_sequence import AppearanceBlink,event_row
from temporal_blink import TemporalBlink
from run_rgb_sequence import crop_grid,crop_key

RESULT=ROOT/'evaluation/results/rgb_sequence'
PROTOCOL=ROOT/'evaluation/rgb_sequence_protocol.json'


def text_sha(path):return hashlib.sha256(path.read_text(encoding='utf-8').encode()).hexdigest()

def dump(path,data):path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')


def box_iou(a,b):
    if a is None or b is None:return 0.
    x1=max(a[0],b[0]);y1=max(a[1],b[1]);x2=min(a[2],b[2]);y2=min(a[3],b[3])
    overlap=max(0.,x2-x1)*max(0.,y2-y1)
    union=max(0.,a[2]-a[0])*max(0.,a[3]-a[1])+max(0.,b[2]-b[0])*max(0.,b[3]-b[1])-overlap
    return overlap/union if union else 0.


def event_iou(a,b):
    intersection=max(0,min(a[1],b[1])-max(a[0],b[0]))
    union=max(a[1],b[1])-min(a[0],b[0])
    return intersection/union if union else 0.


def metrics(tp,fp,fn):
    return dict(tp=tp,fp=fp,fn=fn,precision=tp/(tp+fp) if tp+fp else 0.,recall=tp/(tp+fn) if tp+fn else 0.,
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,f2=5*tp/(5*tp+fp+4*fn) if 5*tp+fp+4*fn else 0.)


def reference_events(blinks,fps,length):
    truth=[];boundary=0;invalid=0
    for blink in blinks:
        first,last=map(int,blink[:2])
        if first<0 or last<first or last>=length:
            invalid+=1;continue  # Never guess, clamp or repair publisher timestamps.
        if first==0 or last==length-1:boundary+=1;continue
        truth.append([first/fps,(last+1)/fps,first,last+1])
    return truth,boundary,invalid


def load_video(work,split,sid,inference_subdir='inference'):
    source_split='train' if split=='calibration' else 'test'
    folder=work/inference_subdir/split/str(sid)
    meta=json.loads((folder/'meta.json').read_text(encoding='utf-8'))
    rows=[json.loads(line) for line in (folder/'localization.jsonl').read_text(encoding='utf-8').splitlines()]
    annotation=json.loads((work/'source'/source_split/str(sid)/'annotation.json').read_text(encoding='utf-8'))
    if annotation['length']!=len(rows) or meta['frames']!=len(rows):raise ValueError(f'Video {sid}: decoded and annotated frame counts differ')
    if annotation['width']!=meta['width'] or annotation['height']!=meta['height']:raise ValueError('Annotation coordinates differ from original frame geometry')
    persons={k:v for k,v in annotation.items() if isinstance(v,dict)}
    target=max(persons,key=lambda k:sum(box[2]*box[3] for box in persons[k]['bbox'] if box is not None))
    reference=persons[target];ious=[];errors=[]
    for i,row in enumerate(rows):
        b=reference['bbox'][i];gt=None if b is None else [b[0],b[1],b[0]+b[2],b[1]+b[3]]
        iou=box_iou(row['face_box'],gt);ious.append(iou)
        if iou>=.5 and row['landmarks'] is not None and reference.get('landmark',[None]*len(rows))[i] is not None:
            # Diagnostic only: standard iBUG68 inner/outer corners, documented by OpenFace AlignDlib.
            # Publisher landmarks are semi-automated references, not manual anatomical ground truth.
            ref=np.asarray(reference['landmark'][i],dtype=float)
            if ref.ndim!=2 or ref.shape[0]<68 or ref.shape[1]<2 or not np.isfinite(ref[:68,:2]).all():continue
            ref=ref[:,:2]
            pred=np.asarray(row['landmarks'],dtype=float)
            a=np.array([(ref[36]+ref[39])/2,(ref[42]+ref[45])/2]);b=np.array([(pred[60]+pred[64])/2,(pred[68]+pred[72])/2])
            a=a[np.argsort(a[:,0])];b=b[np.argsort(b[:,0])];distance=np.linalg.norm(a[0]-a[1])
            if distance>0:errors.append(float(np.linalg.norm(a-b,axis=1).mean()/distance))
    fps=meta['fps'];truth,boundary,invalid=reference_events(reference['blink'],fps,len(rows))
    visible=sum(box is not None for box in reference['bbox'])
    selected_other=0
    for i,row in enumerate(rows):
        if row['face_box'] is None or ious[i]>=.5:continue
        for person,track in persons.items():
            box=track['bbox'][i]
            if person==target or box is None:continue
            if box_iou(row['face_box'],[box[0],box[1],box[0]+box[2],box[1]+box[3]])>=.5:
                selected_other+=1;break
    with np.load(folder/'bank.npz',allow_pickle=False) as bank:probabilities={k:bank[k] for k in bank.files}
    return dict(rows=rows,meta=meta,truth=truth,ious=ious,probabilities=probabilities,
                localization=dict(frames=len(rows),source_fps=fps,duration_s=len(rows)/fps,target=target,
                    reference_people=len(persons),selected_other_reference_person_frames=selected_other,other_person_blinks=sum(len(v['blink']) for k,v in persons.items() if k!=target),
                    boundary_blinks=boundary,invalid_publisher_blink_intervals=invalid,reference_visible_frames=visible,nonmatching_detected_face_frames=sum(r['face_box'] is not None and reference['bbox'][i] is not None and ious[i]<.5 for i,r in enumerate(rows)),landmark_failure_with_detected_face_frames=sum(r['face_box'] is not None and r['landmarks'] is None for r in rows),detected_face_frames=sum(r['face_box'] is not None for r in rows),
                    target_face_iou_ge_05_frames=sum(i>=.5 for i in ious),target_localization_coverage=sum(i>=.5 for i in ious)/visible if visible else 0.,
                    reference_eye_center_error_median_interocular=float(np.median(errors)) if errors else None,
                    reference_eye_center_error_p90_interocular=float(np.quantile(errors,.9)) if errors else None,
                    reference_eye_center_error_evaluated_frames=len(errors)))


def predict(data,config):
    policy=AppearanceBlink(config['close_threshold'],config['min_close_s'],fusion=config['fusion'])
    pair=data['probabilities'][crop_key(config['crop'])+'_'+config['family']]
    output=[];previous_center=None
    for location,probabilities in zip(data['rows'],pair):
        row,previous_center=event_row(location,probabilities,policy,previous_center)
        output.append(row)
    return output


def predict_ear(data,parameters):
    policy=TemporalBlink(parameters)
    return [policy.update({k:row[k] for k in ['frame','timestamp_s','ear','face_box']}) for row in data['rows']]


def predict_fixed_ear(data):
    # Frozen historical EAR cutoff; same native localizer, no startup warmup.
    policy=AppearanceBlink(.5,.04)
    return [{**row,**policy.update(row['frame'],row['timestamp_s'],None if row['ear'] is None else float(row['ear']<.291))} for row in data['rows']]


def match(predicted,truth,ious,threshold,prefix_s=0.,valid_eyes=None):
    predictions=[e for e in predicted if e[0]>=prefix_s]
    targets=[e for e in truth if e[0]>=prefix_s]
    pairs=[]
    for pi,p in enumerate(predictions):
        spatial=float(np.median(ious[p[2]:p[3]])) if p[3]>p[2] else 0.
        if spatial<.5:continue
        for ti,t in enumerate(targets):
            overlap=event_iou(p,t)
            if overlap+1e-12>=threshold:pairs.append((overlap,pi,ti))
    # Maximum-cardinality bipartite matching, with higher temporal IoU tried first.
    adjacency={i:[] for i in range(len(predictions))}
    for overlap,pi,ti in sorted(pairs,reverse=True):adjacency[pi].append(ti)
    assigned={}
    def augment(pi,seen):
        for ti in adjacency[pi]:
            if ti in seen:continue
            seen.add(ti)
            if ti not in assigned or augment(assigned[ti],seen):assigned[ti]=pi;return True
        return False
    for pi in adjacency:augment(pi,set())
    result=metrics(len(assigned),len(predictions)-len(assigned),len(targets)-len(assigned))
    matched_truth=set(assigned)
    missed=[t for i,t in enumerate(targets) if i not in matched_truth]
    result.update(truth_blinks=len(targets),predicted_blinks=len(predictions),
                  missed_with_no_matching_face=sum(not any(v>=.5 for v in ious[t[2]:t[3]]) for t in missed),
                  missed_with_face_in_at_least_one_frame=sum(any(v>=.5 for v in ious[t[2]:t[3]]) for t in missed),
                  missed_face_but_no_geometry_valid_eye_pair=sum(any(v>=.5 for v in ious[t[2]:t[3]]) and not any(valid_eyes[t[2]:t[3]]) for t in missed) if valid_eyes is not None else None,
                  missed_with_geometry_valid_target_eye_pair=sum(any(valid_eyes[t[2]:t[3]]) for t in missed) if valid_eyes is not None else None)
    return result


def score(data,rows):
    events=[row['blink_event'] for row in rows if row.get('blink_event') is not None]
    valid_eyes=[data['ious'][i]>=.5 and all(v is not None for v in row['eye_probabilities']) for i,row in enumerate(rows)] if rows and 'eye_probabilities' in rows[0] else None
    return {'iou_01':match(events,data['truth'],data['ious'],.1,valid_eyes=valid_eyes),'iou_05':match(events,data['truth'],data['ious'],.5,valid_eyes=valid_eyes),
            'post_10s_iou_01':match(events,data['truth'],data['ious'],.1,10.,valid_eyes=valid_eyes),
            'landmark_frames':sum(r['ear'] is not None for r in rows),
            'unknown_state_frames':sum(r['eye_state']=='unknown' for r in rows),
            'valid_paired_eye_crops':sum(all(v is not None for v in r['eye_probabilities']) for r in rows) if rows and 'eye_probabilities' in rows[0] else None}


def aggregate(videos,key='iou_01'):
    values=[v[key] for v in videos.values()]
    result=metrics(sum(v['tp'] for v in values),sum(v['fp'] for v in values),sum(v['fn'] for v in values))
    result.update(truth_blinks=sum(v['truth_blinks'] for v in values),predicted_blinks=sum(v['predicted_blinks'] for v in values),
                  macro_f2=float(np.mean([v['f2'] for v in values])) if values else 0.,videos=len(values))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--stage',choices=['calibration','test'],required=True)
    args=p.parse_args();work=args.work_dir;RESULT.mkdir(parents=True,exist_ok=True)
    protocol=json.loads(PROTOCOL.read_text(encoding='utf-8'))
    spec=protocol['initial_calibration_candidates'] if args.stage=='calibration' else protocol['holdout']
    frozen_path=RESULT/'frozen.json'
    if args.stage=='test' and (RESULT/'test_summary.json').exists():raise ValueError('Holdout already scored; no overwrite')
    if args.stage=='calibration' and (RESULT/'test_summary.json').exists():raise ValueError('New study required: holdout is already seen')
    if args.stage=='test':
        frozen=require_frozen(ROOT)
        selection=json.loads((work/'test_selection.json').read_text(encoding='utf-8'))
        if selection['eyewear_audit_sha256']!=text_sha(work/'test_eyewear_audit.json'):raise ValueError('Eyewear flags changed after inference began')
        if selection['eligibility_sha256']!=text_sha(work/'test_supplement_eyewear_eligibility.json'):raise ValueError('Eligibility changed after inference began')
    data={str(sid):load_video(work,args.stage,sid) for sid in registered_ids(protocol,work,args.stage)}
    audit=json.loads((work/(args.stage+'_eyewear_audit.json')).read_text(encoding='utf-8'))
    if set(audit)!=set(data):raise ValueError('Eyewear audit must cover every registered video, including unclear cases')
    eyewear=[k for k,v in audit.items() if v['glasses']=='yes']
    if args.stage=='calibration':
        grid=[]
        configs=[dict(crop=crop,family=family,fusion=fusion,close_threshold=threshold,min_close_s=minimum)
                 for crop,family,fusion,threshold,minimum in itertools.product(crop_grid(),['pixels','hog','cnn'],['mean','min'],[.35,.5,.65],[.04,.08])]
        configs += [dict(crop=crop,family='cnn',fusion='mean',close_threshold=.5,min_close_s=.08)
                    for crop in protocol.get('calibration_corner_refinement',{}).get('crop_settings',[]) if crop['aligned']]
        for config in configs:
            videos={sid:score(d,predict(d,config)) for sid,d in data.items()}
            pooled=aggregate(videos);glasses=aggregate({sid:videos[sid] for sid in eyewear})
            grid.append(dict(config=config,aggregate=pooled,glasses=glasses,selection=[pooled['macro_f2'],pooled['recall'],pooled['f1'],-pooled['fp']]))
        feasible=[r for r in grid if r['aggregate']['precision']>=.5 and r['glasses']['precision']>=.5]
        best=max(feasible or grid,key=lambda r:tuple(r['selection']) if feasible else (r['aggregate']['f1'],r['aggregate']['recall'],-r['aggregate']['fp']))
        chosen=best['config']
        comparators={'selected':chosen,'raw_corners_same_policy':{**chosen,'crop':{k:v for k,v in chosen['crop'].items() if k!='corner_ema_s'}},
                     'corner_ema_008_same_policy':{**chosen,'crop':{**chosen['crop'],'corner_ema_s':.08}},
                     'corner_ema_016_same_policy':{**chosen,'crop':{**chosen['crop'],'corner_ema_s':.16}},'without_alignment':{**chosen,'crop':{**chosen['crop'],'aligned':False}},
                     'cnn_same_policy':{**chosen,'family':'cnn'},'hog_same_policy':{**chosen,'family':'hog'},
                     'pixels_same_policy':{**chosen,'family':'pixels'},
                     'naive_cnn':dict(crop=dict(aligned=False,width_factor=1.5,aspect=1.),family='cnn',fusion='mean',close_threshold=.5,min_close_s=.04)}
        code=['agent/eye_sequence.py','agent/eye_appearance.py','agent/temporal_blink.py','agent/ear_calibration.py',
              'evaluation/run_rgb_sequence.py','evaluation/score_rgb_sequence.py','test/eye_localizer_host.cpp','test/pfld_wflw98.h','test/ultraface_rfb320.h','evaluation/rgb_protocol.py','agent/run_eye_video.py','evaluation/fetch_mpeblink.py','evaluation/audit_rgb_contacts.py','evaluation/preview_mpeblink_calibration.py']
        assets=next(iter(data.values()))['meta']['inference_assets_sha256']
        frozen=dict(comparators=comparators,selection=best,precision_constraints_met=bool(feasible),
                    code_sha256={name:text_sha(ROOT/name) for name in code},protocol_sha256=text_sha(PROTOCOL),
                    native_executable_sha256=assets['native_executable'],inference_assets_sha256=assets,
                    prior_ear_parameters=json.loads((ROOT/'evaluation/results/recall/parameters.json').read_text(encoding='utf-8')),
                    calibration_bank_sha256={sid:hashlib.sha256((work/'inference/calibration'/sid/'bank.npz').read_bytes()).hexdigest() for sid in data},
                    calibration_eyewear_audit_sha256=text_sha(work/'calibration_eyewear_audit.json'),
                    holdout_source_members_absent=not (work/'source/test').exists(),
                    holdout_eligibility_previews_absent=not (work/'test_eligibility_previews').exists(),
                    archive_central_sha256=hashlib.sha256((work/'mpeblink-central.bin').read_bytes()).hexdigest(),
                    calibration_acquisition_sha256=text_sha(work/'calibration_acquisition.json'))
        if not frozen['holdout_source_members_absent'] or not frozen['holdout_eligibility_previews_absent']:raise ValueError('Holdout source was already acquired')
        dump(RESULT/'calibration_candidates.json',grid);dump(frozen_path,frozen)
        print('Selected '+json.dumps(best),flush=True)
    results={}
    for name,config in {**frozen['comparators'],'previous_ear':None,'fixed_ear_0291':None}.items():
        videos={};output_folder=RESULT/(args.stage+'_events');output_folder.mkdir(exist_ok=True)
        for sid,d in data.items():
            rows=predict_ear(d,frozen['prior_ear_parameters']) if name=='previous_ear' else predict_fixed_ear(d) if name=='fixed_ear_0291' else predict(d,config)
            videos[sid]=score(d,rows)
            if name=='selected':
                with (output_folder/(sid+'.jsonl')).open('w',encoding='utf-8',newline='\n') as out:
                    for row in rows:out.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
        groups={kind:{key:aggregate({sid:v for sid,v in videos.items() if audit[sid]['glasses']==kind},key) for key in ['iou_01','iou_05','post_10s_iou_01']} for kind in ['yes','no','opaque','unclear']}
        cohorts={cohort:{key:aggregate({sid:v for sid,v in videos.items() if (int(sid) in protocol['holdout']['video_ids'])==is_base},key) for key in ['iou_01','iou_05','post_10s_iou_01']} for cohort,is_base in [('base',True),('supplementary',False)]} if args.stage=='test' else {}
        results[name]=dict(videos=videos,cohorts=cohorts,aggregate={key:aggregate(videos,key) for key in ['iou_01','iou_05','post_10s_iou_01']},eyewear_groups=groups)
    summary=dict(split=args.stage,comparators=results,eyewear_audit=audit,localization={sid:d['localization'] for sid,d in data.items()},
                 frames=sum(len(d['rows']) for d in data.values()),duration_s=sum(d['localization']['duration_s'] for d in data.values()),
                 event_matching='single dominant reference track; maximum-cardinality temporal IoU matching with median face IoU >=0.5; wrong-person predictions remain false positives',
                 primary_prefix_s=0.,legacy_baseline_prefix_s=10.,fully_closed_frame_ground_truth=False,eyewear_audit_sha256=text_sha(work/(args.stage+'_eyewear_audit.json')),
                 inference='Windows host native ncnn scalar/SSE2 one thread + host Python CPU; no new QNX runtime or latency claim')
    dump(RESULT/(args.stage+'_summary.json'),summary)
    print(json.dumps({name:value['aggregate'] for name,value in results.items()},indent=2),flush=True)


if __name__=='__main__':main()
