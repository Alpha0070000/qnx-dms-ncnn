"""Prepare the preregistered Eyeblink8 slice; original media remain local."""

import argparse
import hashlib
import json
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

ARCHIVE_URL = "https://www.blinkingmatters.com/files/upload/research/eyeblink8.zip"
ARCHIVE_SHA256 = "856cb82f3437f3c0d94633027cb74cf74186920ca5926aeebb630d715eba9295"
PREFIX = "eyeblink8/1/26122013_223310_cam"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    work = args.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=True)
    archive = work / "eyeblink8.zip"
    if not archive.exists():
        with urllib.request.urlopen(ARCHIVE_URL, timeout=60) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Unexpected archive SHA256; stop and investigate upstream changes")
    with zipfile.ZipFile(archive) as source:
        for extension in (".avi", ".tag", ".txt"):
            name = PREFIX + extension
            destination = work / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with source.open(name) as input_file, destination.open("wb") as output_file:
                shutil.copyfileobj(input_file, output_file)
    timestamps = (work / (PREFIX + ".txt")).read_text()
    times = [(int(i), float(t)) for i, t in (line.split() for line in timestamps.splitlines())]
    selected = [(i, t - times[0][1]) for i, t in times if t - times[0][1] < 60]
    protocol = json.loads(Path(__file__).with_name("frozen_protocol.json").read_text())
    if [i for i, t in selected] != list(range(protocol["selected_frames"])):
        raise ValueError("Timestamp/frame count differs from frozen protocol")
    subprocess.run([args.ffmpeg, "-v", "error", "-y", "-i", str(work / (PREFIX + ".avi")),
                    "-vf", "scale=320:240", "-frames:v", str(len(selected)),
                    "-fps_mode", "passthrough", "-pix_fmt", "bgr24", "-f", "rawvideo",
                    str(work / "independent.bgr")], check=True)
    if (work / "independent.bgr").stat().st_size != len(selected) * 320 * 240 * 3:
        raise ValueError("Decoded raw frame count is incorrect")
    print(f"Prepared {len(selected)} consecutive frames using original capture timestamps.")


if __name__ == "__main__":
    main()
