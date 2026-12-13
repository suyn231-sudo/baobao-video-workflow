"""Probe only whole-frame bars/black in a bounded window; no semantic labels."""
import argparse
import collections
import json
import re
import subprocess
from pathlib import Path


def probe(path, start, length):
    if start < 0 or length <= 0:
        raise ValueError("invalid window")
    path = path.resolve(strict=True)
    info = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", str(path)]))["streams"][0]
    stderr = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-threads", "1", "-ss", str(start),
        "-i", str(path), "-t", str(length), "-an", "-sn", "-vf",
        "cropdetect=limit=24:round=2:reset=1,blackdetect=d=0.10:pix_th=0.10",
        "-f", "null", "-"], capture_output=True, encoding="utf-8", errors="replace", check=True).stderr
    boxes = collections.Counter(re.findall(r"crop=(\d+:\d+:\d+:\d+)", stderr))
    if not boxes:
        raise ValueError("no valid crop observations; check window length and source")
    return dict(source=path.name, start=start, length=length, stream=info, boxes=dict(boxes),
                black_reports=re.findall(r"black_start:[^\r\n]+", stderr))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("start", type=float)
    p.add_argument("duration", type=float)
    args = p.parse_args()
    print(json.dumps(probe(args.input, args.start, args.duration), ensure_ascii=False, indent=2))
