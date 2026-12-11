"""Decode only the preregistered calibration or held-out sessions, without reading labels."""

import argparse
import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path, required=True)
    parser.add_argument('--split', choices=['calibration', 'test'], required=True)
    parser.add_argument('--protocol', type=Path, default=Path(__file__).with_name('calibration_protocol.json'))
    parser.add_argument('--ffmpeg', default='ffmpeg')
    args = parser.parse_args()
    protocol = json.loads(args.protocol.read_text())
    if hashlib.sha256(args.archive.read_bytes()).hexdigest() != protocol['archive_sha256']:
        raise ValueError('Archive hash differs from registered source')
    with zipfile.ZipFile(args.archive) as archive:
        for video in protocol[args.split + '_video_ids']:
            members = [n for n in archive.namelist() if n.startswith(f'eyeblink8/{video}/') and n.endswith('.avi')]
            if len(members) != 1:
                raise ValueError(f'Expected exactly one source video for {video}')
            stem = members[0][:-4]
            work = args.work_dir / str(video)
            work.mkdir(parents=True, exist_ok=True)
            for ext in ('.avi', '.txt', '.tag'):
                with archive.open(stem + ext) as src, (work / ('source' + ext)).open('wb') as dest:
                    shutil.copyfileobj(src, dest)
            times = [float(line.split()[1]) for line in (work / 'source.txt').read_text().splitlines()]
            times = [t - times[0] for t in times]
            selected = [t for t in times if t < protocol['duration_s']]
            (work / 'times.json').write_text(json.dumps(selected) + '\n')
            subprocess.run([args.ffmpeg, '-v', 'error', '-y', '-i', str(work / 'source.avi'),
                            '-vf', 'scale=320:240', '-frames:v', str(len(selected)),
                            '-fps_mode', 'passthrough', '-pix_fmt', 'bgr24', '-f', 'rawvideo',
                            str(work / 'frames.bgr')], check=True)
            if (work / 'frames.bgr').stat().st_size != len(selected) * 320 * 240 * 3:
                raise ValueError('Wrong decoded frame count')
            print(f'{args.split} video {video}: {len(selected)} frames, {selected[-1]:.6f}s', flush=True)


if __name__ == '__main__':
    main()
