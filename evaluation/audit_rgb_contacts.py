"""LOCAL source-only contact sheets for eyewear eligibility; no predictions."""

from rgb_protocol import registered_ids,require_frozen

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--split',choices=['calibration','test'],required=True)
    p.add_argument('--available',action='store_true',help='Calibration-only preview while acquisition completes')
    args=p.parse_args();protocol=json.loads((ROOT/'evaluation/rgb_sequence_protocol.json').read_text(encoding='utf-8'))
    if args.split=='test' and (args.available or not (ROOT/'evaluation/results/rgb_sequence/frozen.json').exists()):raise ValueError('Freeze before inspecting any test image')
    if args.split=='test':require_frozen(ROOT)
    spec=protocol['initial_calibration_candidates'] if args.split=='calibration' else protocol['holdout']
    tiles=[];record={}
    for sid in registered_ids(protocol,args.work_dir,args.split):
        folder=args.work_dir/'source'/spec['split']/str(sid)
        if args.available and (not (folder/'video.mp4').exists() or not (folder/'annotation.json').exists()):continue
        annotation=json.loads((folder/'annotation.json').read_text(encoding='utf-8'))
        people={k:v for k,v in annotation.items() if isinstance(v,dict)}
        person=max(people,key=lambda k:sum(b[2]*b[3] for b in people[k]['bbox'] if b is not None))
        boxes=people[person]['bbox'];visible=[i for i,b in enumerate(boxes) if b is not None]
        cap=cv2.VideoCapture(str(folder/'video.mp4'))
        tile=np.full((160,450,3),240,np.uint8)
        cv2.putText(tile,f"{spec['split']}/{sid} {person}",(5,20),0,.5,(0,0,0),1)
        frames=[]
        for col,target in enumerate([0,len(boxes)//2,len(boxes)-1]):
            frame=min(visible,key=lambda i:abs(i-target));frames.append(frame)
            cap.set(cv2.CAP_PROP_POS_FRAMES,frame);ok,image=cap.read()
            if not ok:raise ValueError('Source-only audit frame could not be read')
            x,y,w,h=map(int,boxes[frame]);x=max(x,0);y=max(y,0)
            crop=image[y:min(image.shape[0],y+h),x:min(image.shape[1],x+w)]
            if crop.size:tile[28:156,col*150+5:col*150+133]=cv2.resize(crop,(128,128))
        cap.release();tiles.append(tile);record[str(sid)]={'target':person,'source_frames':frames}
    for page in range((len(tiles)+5)//6):
        image=np.concatenate(tiles[page*6:page*6+6],axis=0)
        path=args.work_dir/f'{args.split}-contacts-{page}.png';cv2.imwrite(str(path),image);print(path,flush=True)
    (args.work_dir/(args.split+'_contact_sources.json')).write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8',newline='\n')
    print('LOCAL eyewear audit only: no identity recognition, no predicted scores, no blink relabeling')


if __name__=='__main__':main()
