"""Run full-frame localization/crop/classification without loading source labels."""

from rgb_protocol import registered_ids,reject_tracking_on_test,require_frozen

import argparse
import hashlib
import itertools
import shutil
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent'))
from eye_appearance import IntelEye,appearance_probability
from eye_sequence import NativeLocalizer,ear_from_points,eye_crop,CornerStabilizer,crop_options
from face_tracker import FaceTracker


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def crop_grid():
    return [dict(aligned=a,width_factor=w,aspect=h) for a,w,h in itertools.product([False,True],[1.5,2.],[.6,1.])]


def crop_key(config):
    base=f"a{int(config['aligned'])}_w{config['width_factor']:g}_h{config['aspect']:g}"
    return base+(f"_e{config['corner_ema_s']:g}" if config.get('corner_ema_s',0)>0 else '')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--appearance-dir',type=Path,required=True)
    p.add_argument('--localizer',type=Path,required=True)
    p.add_argument('--models',type=Path,nargs=4,required=True,metavar=('FACE_PARAM','FACE_BIN','PFLD_PARAM','PFLD_BIN'))
    p.add_argument('--split',choices=['calibration','test'],required=True)
    p.add_argument('--refine-corners-only',action='store_true',help='Calibration-only append of preregistered corner-stability ablation')
    p.add_argument('--calibration-ids',type=int,nargs='+',help='Only registered calibration IDs, for coverage additions')
    p.add_argument('--track',action='store_true',help='IoU-continuity single-person tracking instead of largest-face selection (requires fresh localization)')
    args=p.parse_args()
    reject_tracking_on_test(args.track,args.split)
    work=args.work_dir
    protocol=json.loads((ROOT/'evaluation/rgb_sequence_protocol.json').read_text(encoding='utf-8'))
    frozen_path=ROOT/'evaluation/results/rgb_sequence/frozen.json'
    if args.split=='test':
        frozen=require_frozen(ROOT)
        if digest(args.localizer)!=frozen['native_executable_sha256']:raise ValueError('Localizer binary changed')
        geometries=list({crop_key(v['crop']):v['crop'] for v in frozen['comparators'].values()}.values())
    else:geometries=protocol['calibration_corner_refinement']['crop_settings'] if args.refine_corners_only else crop_grid()
    if args.refine_corners_only and args.split!='calibration':raise ValueError('Refinement is calibration only')
    spec=protocol['initial_calibration_candidates'] if args.split=='calibration' else protocol['holdout']
    learned={name:json.loads((args.appearance_dir/'models'/filename).read_text(encoding='utf-8'))
             for name,filename in [('pixels','selected.json'),('hog','hog_reference.json')]}
    cnn=IntelEye(args.appearance_dir/'open_closed_eye.onnx')
    provenance={role:digest(path) for role,path in zip(['native_executable','face_param','face_bin','landmark_param','landmark_bin','pixels','hog','cnn'],[args.localizer,*args.models,args.appearance_dir/'models/selected.json',args.appearance_dir/'models/hog_reference.json',args.appearance_dir/'open_closed_eye.onnx'])}
    if args.split=='test' and provenance!=frozen['inference_assets_sha256']:raise ValueError('Inference assets differ from frozen calibration')
    out=work/('inference_tracked' if args.track else 'inference')/args.split;out.mkdir(parents=True,exist_ok=True)
    ids=registered_ids(protocol,work,args.split)
    if args.calibration_ids:
        if args.split!='calibration' or not set(args.calibration_ids)<=set(ids):raise ValueError('Only registered calibration subsets are permitted')
        ids=args.calibration_ids
    if args.split=='test':
        snapshot=dict(ids=ids,eyewear_audit_sha256=hashlib.sha256((work/'test_eyewear_audit.json').read_text(encoding='utf-8').encode()).hexdigest(),
                      eligibility_sha256=hashlib.sha256((work/'test_supplement_eyewear_eligibility.json').read_text(encoding='utf-8').encode()).hexdigest())
        guard=work/'test_selection.json'
        if guard.exists() and json.loads(guard.read_text(encoding='utf-8'))!=snapshot:raise ValueError('Test cohort or eyewear flags changed after inference began')
        guard.write_text(json.dumps(snapshot,indent=2)+'\n',encoding='utf-8',newline='\n')
    for sid in ids:
        source=work/'source'/spec['split']/str(sid)/'video.mp4'
        folder=out/str(sid);folder.mkdir(exist_ok=True)
        bank=folder/'bank.npz'
        if args.split=='test' and bank.exists():raise ValueError('Test video already processed; do not overwrite')
        signature={'video_sha256':digest(source),'assets':provenance}
        existing=folder/'localization.jsonl';info=folder/'localization_sources.json'
        locations=None
        if existing.exists():
            if json.loads(info.read_text(encoding='utf-8'))!=signature:raise ValueError('Cached localization provenance differs')
            locations=[json.loads(line) for line in existing.read_text(encoding='utf-8').splitlines()]
        if args.track and locations is not None:raise ValueError('--track requires fresh localization (remove cached localization.jsonl or use a fresh work-dir)')
        cap=cv2.VideoCapture(str(source))
        if not cap.isOpened():raise ValueError('Cannot open source video')
        width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH));height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT));fps=float(cap.get(cv2.CAP_PROP_FPS))
        if not np.isfinite(fps) or fps<=0:raise ValueError('Invalid source FPS')
        batches={crop_key(g):[] for g in geometries};positions={k:[] for k in batches};reasons={k:[] for k in batches}
        rows=[];index=0;localizer=None;tracker=FaceTracker() if args.track else None
        stabilizers={crop_key(g):CornerStabilizer(g.get('corner_ema_s',0)) for g in geometries}
        with (folder/('native.log' if locations is None else 'native-crop-reprocess.log')).open('wb') as log:
            if locations is None:localizer=NativeLocalizer(args.localizer,args.models,width,height,log)
            try:
                while True:
                    ok,image=cap.read()
                    if not ok:break
                    row=localizer.frame(image) if locations is None else locations[index]
                    if row['frame']!=index:raise ValueError('Native frame numbering differs')
                    if tracker is not None:
                        faces=row.get('faces')
                        if not isinstance(faces,list):raise ValueError('--track requires a localizer that emits a faces[] list')
                        box,landmarks=tracker.select(faces,index/fps)
                        row={**row,'face_box':box,'landmarks':landmarks}
                    row={**row,'timestamp_s':index/fps,'ear':ear_from_points(row['landmarks'])}
                    rows.append(row)
                    for geometry in geometries:
                        key=crop_key(geometry);status=[]
                        crop_points=stabilizers[key].update(row['landmarks'],row['face_box'],row['timestamp_s'])
                        for eye in [0,1]:
                            patch,reason=eye_crop(image,crop_points,row['face_box'],eye,**crop_options(geometry))
                            status.append(reason)
                            if patch is not None:batches[key].append(patch);positions[key].append((index,eye))
                        reasons[key].append(status)
                    index+=1
            finally:
                cap.release()
                if localizer is not None:localizer.close()
        if locations is not None and len(locations)!=index:raise ValueError('Cached localization frame count differs')
        if not rows:raise ValueError('Empty video')
        if locations is None:
            existing.write_text(''.join(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n' for row in rows),encoding='utf-8',newline='\n')
            info.write_text(json.dumps(signature,indent=2)+'\n',encoding='utf-8',newline='\n')
        probabilities={}
        if args.refine_corners_only:
            if not (folder/'initial_bank.npz').exists():shutil.copyfile(bank,folder/'initial_bank.npz')
            with np.load(bank,allow_pickle=False) as old:probabilities={k:old[k] for k in old.files}
        for geometry in geometries:
            key=crop_key(geometry);images=np.asarray(batches[key],dtype=np.uint8)
            for family in ['pixels','hog','cnn']:
                values=np.full((index,2),np.nan,dtype=np.float32)
                if len(images):
                    prediction=cnn.probabilities(images) if family=='cnn' else appearance_probability(images,learned[family])
                    for (frame,eye),value in zip(positions[key],prediction):values[frame,eye]=value
                probabilities[key+'_'+family]=values
        np.savez_compressed(bank,**probabilities)
        meta={'width':width,'height':height,'fps':fps,'frames':index,'source_video_sha256':signature['video_sha256'],
              'inference_assets_sha256':provenance,'crop_reasons':reasons,'scope':'Full source RGB frames; no source labels supplied to inference'}
        if args.refine_corners_only:
            prior=json.loads((folder/'meta.json').read_text(encoding='utf-8'));meta['crop_reasons']={**prior['crop_reasons'],**reasons}
        (folder/'meta.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8',newline='\n')
        print(f'{args.split}/{sid}: {index} full-resolution frames at {fps:g} fps, {len(geometries)} crop geometries',flush=True)


if __name__=='__main__':main()
