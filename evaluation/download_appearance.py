"""Download registered eye-patch sources without decoding held-out images."""

import argparse
import concurrent.futures
import hashlib
import json
import math
import subprocess
import time
import urllib.request
from pathlib import Path

try:
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work-dir',type=Path,required=True)
    p.add_argument('--split',choices=['calibration','test'],required=True)
    args=p.parse_args()
    protocol=json.loads((ROOT/'evaluation/appearance_protocol.json').read_text())
    sources=json.loads((ROOT/'evaluation/appearance_sources.json').read_text())
    if args.split=='test' and not (ROOT/'evaluation/results/appearance/frozen.json').exists():
        raise ValueError('Freeze selected parameters and code before acquiring held-out subject data')
    ids=(protocol['calibration']['RTBENE']['train_subjects']+protocol['calibration']['RTBENE']['validation_subjects']
         if args.split=='calibration' else protocol['holdout']['RTBENE']['subjects'])
    folder=args.work_dir/'rtbene';folder.mkdir(parents=True,exist_ok=True)
    descriptors=[f for f in sources['files'] if f['key']=='rt_bene_subjects.csv' or any(f['key'].startswith(f's{i:03d}_') for i in ids)]
    jobs=[];pending=[];chunk=3*1024*1024
    for f in descriptors:
        dest=folder/f['key'];md5=f['checksum'].split(':')[1]
        if dest.exists() and hashlib.md5(dest.read_bytes()).hexdigest()==md5:continue
        parts=folder/(f['key']+'.parts');parts.mkdir(exist_ok=True)
        pending.append((f,dest,parts))
        for i in range(math.ceil(f['size']/chunk)):
            start=i*chunk;end=min(f['size'],start+chunk)-1
            part=parts/f'{i:04d}'
            if not part.exists() or part.stat().st_size!=end-start+1 or not part.with_suffix('.verified').exists():
                jobs.append((f['key'],start,end,part))
    def fetch(job):
        name,start,end,dest=job
        url=f'https://zenodo.org/records/3685316/files/{name}?download=1'
        for attempt in range(3):
            try:
                # curl uses the host's normal certificate validation. No TLS bypass.
                temporary=dest.with_suffix('.partial')
                response=subprocess.run(['curl','--fail','--location','--silent','--show-error',
                    '--range',f'{start}-{end}','--max-time','120','--max-filesize',str(end-start+1),
                    '--output',str(temporary),'--write-out','%{http_code}',url],capture_output=True,text=True)
                if response.returncode or response.stdout.strip()!='206':
                    raise ValueError(f'Public range download failed: {response.stderr[-300:]}')
                if temporary.stat().st_size!=end-start+1:raise ValueError('Incomplete response')
                temporary.replace(dest)
                dest.with_suffix('.verified').write_text(f'{start}-{end}\n')
                return name
            except Exception:
                if attempt==2:raise
                time.sleep(3*(attempt+1))
    errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futures=[pool.submit(fetch,j) for j in jobs]
        for i,future in enumerate(concurrent.futures.as_completed(futures)):
            try:print(f'{i+1}/{len(jobs)} range complete: {future.result()}',flush=True)
            except Exception as error:
                errors.append(str(error));print(f'Range failed after retries: {error}',flush=True)
    for f,dest,parts in pending:
        expected_parts=[(parts/f'{i:04d}',min(chunk,f['size']-i*chunk)) for i in range(math.ceil(f['size']/chunk))]
        if any(not part.exists() or part.stat().st_size!=size for part,size in expected_parts):
            continue
        with dest.open('wb') as out:
            for i in range(math.ceil(f['size']/chunk)):out.write((parts/f'{i:04d}').read_bytes())
        if dest.stat().st_size!=f['size'] or hashlib.md5(dest.read_bytes()).hexdigest()!=f['checksum'].split(':')[1]:
            raise ValueError(f'Publisher size/checksum mismatch for {dest.name}')
        print(f'{dest.name} publisher MD5 verified',flush=True)
    if errors:raise RuntimeError(f'{len(errors)} ranges failed; complete verified files retained for resume')
    print(f'{args.split}: requested RT-BENE subjects {ids} only',flush=True)


if __name__=='__main__':main()
