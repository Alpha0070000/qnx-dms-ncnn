"""Sparse acquisition of registered MPEblink ZIP members, with CRC verification.

No image decoding. Test members require an existing frozen sequence manifest.
Raw source members stay outside the source repository. Whole ZIP MD5 is not
claimed when only ranges are acquired.
"""

from rgb_protocol import registered_ids,require_frozen

import argparse
import concurrent.futures
import hashlib
import json
import struct
import subprocess
import time
import zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def fetch_range(url,start,length,dest):
    for attempt in range(4):
        temporary=dest.with_suffix(dest.suffix+'.partial')
        response=subprocess.run(['curl','--fail','--location','--silent','--show-error',
            '--range',f'{start}-{start+length-1}','--max-time','90','--max-filesize',str(length),
            '--output',str(temporary),'--write-out','%{http_code}',url],capture_output=True,text=True)
        if response.returncode==0 and response.stdout.strip()=='206' and temporary.stat().st_size==length:
            temporary.replace(dest)
            return
        if attempt==3:raise RuntimeError(f'Range {start}+{length} failed: {response.stderr[-180:]}')
        time.sleep(2*(attempt+1))


def central_entries(raw):
    entries=[];index=0
    while index<len(raw):
        fields=struct.unpack_from('<4s6H3I5H2I',raw,index)
        if fields[0]!=b'PK\x01\x02':raise ValueError('Invalid central directory')
        n,x,c=fields[10:13];name=raw[index+46:index+46+n].decode('utf-8')
        offset=fields[-1];size=fields[9];compressed=fields[8]
        extra=raw[index+46+n:index+46+n+x];position=0
        while position<len(extra):
            tag,length=struct.unpack_from('<HH',extra,position)
            if tag==1:
                payload=extra[position+4:position+4+length];cursor=0
                if size==0xffffffff:size=struct.unpack_from('<Q',payload,cursor)[0];cursor+=8
                if compressed==0xffffffff:compressed=struct.unpack_from('<Q',payload,cursor)[0];cursor+=8
                if offset==0xffffffff:offset=struct.unpack_from('<Q',payload,cursor)[0]
            position+=4+length
        entries.append(dict(name=name,compressed=compressed,size=size,crc=fields[7],method=fields[4],offset=offset))
        index+=46+n+x+c
    return entries


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--split',choices=['calibration','test'],required=True)
    p.add_argument('--base-only',action='store_true',help='Acquire only fixed base test cohort while eligibility audit is pending')
    args=p.parse_args();work=args.work_dir;work.mkdir(parents=True,exist_ok=True)
    protocol=json.loads((ROOT/'evaluation/rgb_sequence_protocol.json').read_text(encoding='utf-8'))
    if args.split=='test' and not (ROOT/'evaluation/results/rgb_sequence/frozen.json').exists():
        raise ValueError('Freeze and push the sequence pipeline before test acquisition')
    if args.split=='test':require_frozen(ROOT)
    spec=protocol['initial_calibration_candidates'] if args.split=='calibration' else protocol['holdout']
    source=protocol['archive'];url=source['url'];central=work/'mpeblink-central.bin'
    if not central.exists():fetch_range(url,source['central_offset'],source['central_size'],central)
    entries=central_entries(central.read_bytes());members=[];jobs=[]
    ids=spec['video_ids'] if args.split=='test' and args.base_only else registered_ids(protocol,work,args.split)
    for sid in ids:
        for filename in ['annotation.json','video.mp4']:
            name=f"MPEblink/{spec['split']}/{sid}/{filename}"
            entry=next(e for e in entries if e['name']==name)
            folder=work/'source'/spec['split']/str(sid);folder.mkdir(parents=True,exist_ok=True)
            dest=folder/filename
            if dest.exists() and dest.stat().st_size==entry['size'] and zlib.crc32(dest.read_bytes())==entry['crc']:
                members.append((entry,dest,None,None));continue
            header=folder/(filename+'.header')
            if not header.exists():fetch_range(url,entry['offset'],30,header)
            fields=struct.unpack('<4s5H3I2H',header.read_bytes())
            if fields[0]!=b'PK\x03\x04':raise ValueError('Invalid ZIP local header')
            payload_start=entry['offset']+30+fields[-2]+fields[-1]
            parts=folder/(filename+'.parts');parts.mkdir(exist_ok=True);chunk=3*1024*1024
            segments=[]
            for number,start in enumerate(range(0,entry['compressed'],chunk)):
                length=min(chunk,entry['compressed']-start);part=parts/f'{number:04d}'
                segments.append(part)
                if not part.exists() or part.stat().st_size!=length:jobs.append((payload_start+start,length,part))
            members.append((entry,dest,segments,folder))
    errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures={pool.submit(fetch_range,url,*job):job for job in jobs}
        for i,future in enumerate(concurrent.futures.as_completed(futures)):
            try:future.result();print(f'{i+1}/{len(jobs)} range complete',flush=True)
            except Exception as error:errors.append(str(error));print(str(error),flush=True)
    if errors:raise RuntimeError(f'{len(errors)} failed ranges; resume keeps complete verified responses')
    audit=[]
    for entry,dest,parts,folder in members:
        if parts is not None:
            packed=b''.join(part.read_bytes() for part in parts)
            if entry['method']==8:payload=zlib.decompress(packed,-15)
            elif entry['method']==0:payload=packed
            else:raise ValueError('Unsupported ZIP compression')
            if len(payload)!=entry['size'] or zlib.crc32(payload)!=entry['crc']:raise ValueError('ZIP member CRC mismatch')
            dest.write_bytes(payload)
        audit.append(dict(member=entry['name'],size=entry['size'],crc32=f"{entry['crc']:08x}",sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
    (work/(args.split+'_acquisition.json')).write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(f'{args.split}: {len(audit)} source members CRC-verified; no image decoded',flush=True)


if __name__=='__main__':main()
