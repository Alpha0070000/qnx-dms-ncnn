"""Decode only registered subject IDs; original crops/labels remain local."""

import argparse
import csv
import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path

import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def selected(items,cap=100):
    return sorted(items,key=lambda item:hashlib.sha256(item[0].encode()).hexdigest())[:cap]


def decode(data):
    image=cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None:raise ValueError('Source image could not be decoded')
    return cv2.resize(image,(32,32),interpolation=cv2.INTER_AREA if min(image.shape[:2])>=32 else cv2.INTER_LINEAR)


def mrl_examples(archive,ids):
    result=[]
    with zipfile.ZipFile(archive) as source:
        by_subject={s:{0:[],1:[]} for s in ids}
        for name in source.namelist():
            if not name.endswith('.png'):continue
            parts=Path(name).stem.split('_')
            sid=int(parts[0][1:])
            if sid not in ids:continue  # Do not inspect labels or decode held-out members.
            label=1-int(parts[4])  # Publisher 0=closed, 1=open -> our 1=closed.
            meta={'dataset':'MRL','subject':sid,'glasses':int(parts[3]),'light':int(parts[6]),'reflection':int(parts[5]),'sensor':parts[7]}
            by_subject[sid][label].append((name,label,meta))
        for sid in ids:
            for label in (0,1):
                for name,y,meta in selected(by_subject[sid][label]):
                    result.append((decode(source.read(name)),y,{**meta,'source_name':name}))
    return result


def rtbene_examples(folder,ids):
    result=[]
    for sid in ids:
        stem=f's{sid:03d}'
        labels={0:[],1:[]}
        with (folder/(stem+'_blink_labels.csv')).open(newline='') as f:
            for name,value in csv.reader(f):
                if not name.startswith('left_') or float(value)==.5:continue
                label=int(float(value))  # Publisher 0=open, 1=closed, .5=uncertain.
                labels[label].append((name,label))
        with tarfile.open(folder/(stem+'_noglasses_eyes.tar')) as source:
            for label in (0,1):
                for name,y in selected(labels[label]):
                    member=f'{stem}_noglasses/natural/left/{name}'
                    data=source.extractfile(member).read()
                    result.append((decode(data),y,{'dataset':'RTBENE','subject':sid,'glasses':0,'light':None,'reflection':None,
                                                  'pose':'natural_unquantified','source_name':member}))
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--split',choices=['calibration','test'],required=True)
    args=p.parse_args()
    protocol=json.loads((ROOT/'evaluation/appearance_protocol.json').read_text())
    if args.split=='test' and not (ROOT/'evaluation/results/appearance/frozen.json').exists():
        raise ValueError('Freeze model and code before decoding held-out subjects')
    archive=args.work_dir/'mrl-complete.zip'
    if archive.stat().st_size!=341866898:raise ValueError('Incomplete MRL archive')
    splits=['train','validation'] if args.split=='calibration' else ['test']
    cache=args.work_dir/'cache';cache.mkdir(exist_ok=True)
    for split in splits:
        if split=='test':
            mrl_ids=protocol['holdout']['MRL']['subjects'];rt_ids=protocol['holdout']['RTBENE']['subjects']
        else:
            mrl_ids=protocol['calibration']['MRL'][split+'_subjects'];rt_ids=protocol['calibration']['RTBENE'][split+'_subjects']
        examples=mrl_examples(archive,mrl_ids)+rtbene_examples(args.work_dir/'rtbene',rt_ids)
        images=np.stack([e[0] for e in examples]);labels=np.asarray([e[1] for e in examples],dtype=np.int8)
        metadata=[e[2] for e in examples]
        np.savez_compressed(cache/(split+'.npz'),images=images,labels=labels)
        (cache/(split+'_metadata.json')).write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8',newline='\n')
        print(f'{split}: {len(examples)} images, closed={int(labels.sum())}, subjects split by ID',flush=True)


if __name__=='__main__':main()
