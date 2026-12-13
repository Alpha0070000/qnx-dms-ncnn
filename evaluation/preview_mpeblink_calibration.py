"""Source-only prefix previews for transparent-glasses coverage; holdout guarded.

A partial MP4 is never an evaluation input and cannot pass full-member CRC.
Only annotation members are acquired in full here; source video is fetched
fully and CRC checked before any pipeline evaluation.
"""

import argparse
import concurrent.futures
import json
import struct
import zlib
from pathlib import Path

import cv2
import numpy as np

from fetch_mpeblink import ROOT,central_entries,fetch_range
from rgb_protocol import require_frozen


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--count',type=int,default=80)
    p.add_argument('--split',choices=['calibration','test'],default='calibration')
    args=p.parse_args();work=args.work_dir
    protocol=json.loads((ROOT/'evaluation/rgb_sequence_protocol.json').read_text(encoding='utf-8'))
    frozen=(ROOT/'evaluation/results/rgb_sequence/frozen.json').exists()
    if args.split=='calibration' and frozen:raise ValueError('Calibration coverage audit must precede final freeze')
    if args.split=='test' and not frozen:raise ValueError('Freeze before ANY test-source preview')
    if args.split=='test':require_frozen(ROOT)
    entries=central_entries((work/'mpeblink-central.bin').read_bytes());url=protocol['archive']['url']
    source_split='train' if args.split=='calibration' else 'test'
    excluded=set(protocol['initial_calibration_candidates']['video_ids'] if args.split=='calibration' else protocol['holdout']['video_ids'])
    videos=sorted([e for e in entries if e['name'].startswith(f'MPEblink/{source_split}/') and e['name'].endswith('/video.mp4') and int(e['name'].split('/')[2]) not in excluded],key=lambda e:int(e['name'].split('/')[2]))[:args.count]
    if args.split=='calibration' and 'calibration_preview_pool_snapshot' in protocol:
        pool=set(protocol['calibration_preview_pool_snapshot']['ordered_video_ids'])
        videos=sorted([e for e in entries if e['name'].startswith('MPEblink/train/') and e['name'].endswith('/video.mp4') and int(e['name'].split('/')[2]) in pool],key=lambda e:int(e['name'].split('/')[2]))[:args.count]
    folder=work/('eligibility_previews' if args.split=='calibration' else 'test_eligibility_previews');folder.mkdir(exist_ok=True)
    def acquire(entry):
        sid=entry['name'].split('/')[2];target=folder/sid;target.mkdir(exist_ok=True)
        preview=target/'preview.mp4'
        if not preview.exists():
            packed=target/'video-prefix.pack';length=min(entry['compressed'],512*1024)
            fetch_range(url,entry['offset'],length,packed)
            data=packed.read_bytes();header=struct.unpack_from('<4s5H3I2H',data)
            start=30+header[-2]+header[-1]
            payload=zlib.decompressobj(-15).decompress(data[start:]) if entry['method']==8 else data[start:]
            preview.write_bytes(payload)
        annotation=target/'annotation.json'
        e=next(e for e in entries if e['name']==f'MPEblink/{source_split}/{sid}/annotation.json')
        if not annotation.exists():
            packed=target/'annotation.pack';fetch_range(url,e['offset'],e['compressed']+1024,packed)
            data=packed.read_bytes();header=struct.unpack_from('<4s5H3I2H',data);start=30+header[-2]+header[-1]
            payload=zlib.decompress(data[start:start+e['compressed']],-15)
            if len(payload)!=e['size'] or zlib.crc32(payload)!=e['crc']:raise ValueError('Annotation CRC mismatch')
            annotation.write_bytes(payload)
        cap=cv2.VideoCapture(str(preview));ok,image=cap.read();cap.release()
        if not ok:return sid,None,'First frame unavailable in prefix; no eligibility conclusion'
        d=json.loads(annotation.read_text(encoding='utf-8'));people={k:v for k,v in d.items() if isinstance(v,dict)}
        person=max(people,key=lambda k:sum(b[2]*b[3] for b in people[k]['bbox'] if b is not None));box=people[person]['bbox'][0]
        if box is None:return sid,None,'Dominant target absent in first frame; no eligibility conclusion'
        x,y,w,h=map(int,box);x=max(x,0);y=max(y,0);crop=image[y:min(image.shape[0],y+h),x:min(image.shape[1],x+w)]
        if not crop.size:return sid,None,'Empty first-frame reference crop'
        tile=np.full((190,170,3),240,np.uint8);tile[27:187,5:165]=cv2.resize(crop,(160,160));cv2.putText(tile,f'{source_split}/{sid}',(5,19),0,.5,(0,0,0),1)
        return sid,tile,'Source first frame only; no model predictions; full video CRC pending'
    records={};tiles={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures={pool.submit(acquire,e):e for e in videos}
        for future in concurrent.futures.as_completed(futures):
            sid=futures[future]['name'].split('/')[2]
            try:
                sid,tile,note=future.result();records[sid]=note
                if tile is not None:tiles[sid]=tile
            except Exception as error:records[sid]='Preview failed: '+str(error)
            print(f'{args.split} eligibility preview {sid}: {records[sid]}',flush=True)
    ordered=[tiles[k] for k in sorted(tiles,key=int)]
    for page in range((len(ordered)+23)//24):
        canvas=np.full((6*190,4*170,3),240,np.uint8)
        for i,tile in enumerate(ordered[page*24:page*24+24]):canvas[(i//4)*190:(i//4+1)*190,(i%4)*170:(i%4+1)*170]=tile
        cv2.imwrite(str(work/f'{args.split}-eligibility-{page}.png'),canvas)
    (work/(args.split+'_eligibility_previews.json')).write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':main()
