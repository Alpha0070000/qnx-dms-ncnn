"""Stream a full RGB video through native localization and frozen blink policy.

Host-only experiment. Capture timestamps are frame/fps, not inference wall time.
No source annotations are accepted. Native logs go to a separate file.
"""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from eye_appearance import IntelEye,appearance_probability
from eye_sequence import AppearanceBlink,NativeLocalizer,ear_from_points,eye_crop,event_row,CornerStabilizer,crop_options

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--video',type=Path,required=True)
    p.add_argument('--parameters',type=Path,required=True)
    p.add_argument('--localizer',type=Path,required=True)
    p.add_argument('--appearance-dir',type=Path,required=True)
    p.add_argument('--models',type=Path,nargs=4,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();frozen=json.loads(args.parameters.read_text(encoding='utf-8'));config=frozen['comparators']['selected']
    for name,h in frozen['code_sha256'].items():
        if hashlib.sha256((ROOT/name).read_text(encoding='utf-8').encode()).hexdigest()!=h:raise ValueError('Frozen code changed: '+name)
    family=config['family']
    appearance=args.appearance_dir/('open_closed_eye.onnx' if family=='cnn' else 'models/selected.json' if family=='pixels' else 'models/hog_reference.json')
    assets=[args.localizer,*args.models,appearance];roles=['native_executable','face_param','face_bin','landmark_param','landmark_bin',family]
    for role,path in zip(roles,assets):
        if hashlib.sha256(path.read_bytes()).hexdigest()!=frozen['inference_assets_sha256'][role]:raise ValueError('Frozen asset differs: '+role)
    classifier=IntelEye(appearance) if family=='cnn' else json.loads(appearance.read_text(encoding='utf-8'))
    policy=AppearanceBlink(config['close_threshold'],config['min_close_s'],fusion=config['fusion'])
    cap=cv2.VideoCapture(str(args.video))
    if not cap.isOpened():raise ValueError('Cannot open video')
    width=int(cap.get(cv2.CAP_PROP_FRAME_WIDTH));height=int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT));fps=float(cap.get(cv2.CAP_PROP_FPS))
    if not np.isfinite(fps) or fps<=0:raise ValueError('Invalid source frame rate')
    args.output.parent.mkdir(parents=True,exist_ok=True)
    index=0;previous_center=None;stabilizer=CornerStabilizer(config['crop'].get('corner_ema_s',0))
    with args.output.open('w',encoding='utf-8',newline='\n') as out,args.output.with_suffix('.native.log').open('wb') as log:
        localizer=NativeLocalizer(args.localizer,args.models,width,height,log)
        try:
            while True:
                ok,image=cap.read()
                if not ok:break
                location=localizer.frame(image)
                if location['frame']!=index:raise ValueError('Native frame index differs')
                location.update(timestamp_s=index/fps,ear=ear_from_points(location['landmarks']))
                pair=np.full(2,np.nan,dtype=np.float32);patches=[];eyes=[]
                crop_points=stabilizer.update(location['landmarks'],location['face_box'],location['timestamp_s'])
                for eye in [0,1]:
                    patch,reason=eye_crop(image,crop_points,location['face_box'],eye,**crop_options(config['crop']))
                    if patch is not None:patches.append(patch);eyes.append(eye)
                if patches:
                    probabilities=classifier.probabilities(patches) if family=='cnn' else appearance_probability(patches,classifier)
                    for eye,value in zip(eyes,probabilities):pair[eye]=value
                row,previous_center=event_row(location,pair,policy,previous_center)
                out.write(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n');out.flush();index+=1
        finally:cap.release();localizer.close()
    print(json.dumps(dict(frames=index,blink_count=policy.count,source_fps=fps,output=str(args.output),
                          environment='Host CPU; no QNX runtime or online-throughput claim')))


if __name__=='__main__':main()
