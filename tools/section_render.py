"""Lossless chapter cache for trusted, declared FFmpeg graphs. See 使用说明.txt."""
import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIPELINE = HERE / "pipeline.py"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("workshop_pipeline", PIPELINE)
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def capture(cmd):
    return subprocess.check_output(cmd, encoding="utf-8")


def plan(manifest):
    root = manifest.parent
    m = json.loads(manifest.read_text(encoding="utf-8-sig"))
    fps, width, height = m["fps"], m["width"], m["height"]
    if type(fps) is not int or fps <= 0 or 48000 % fps or min(width, height) < 1:
        raise ValueError("need positive dimensions and integer FPS dividing 48000")
    shared = [fps, width, height, digest(Path(__file__)), capture(["ffmpeg", "-version"])]
    start, rows, seen, hashes = 0, [], set(), {}
    for u in m["units"]:
        if u["id"] in seen or type(u["frames"]) is not int or u["frames"] < 1:
            raise ValueError("duplicate ID or invalid length")
        seen.add(u["id"])
        graph = u["graph"]
        files = sorted(set(m.get("shared", []) + [graph] + u["inputs"] + u.get("deps", [])))
        for name in files:
            p = (root / name).resolve()
            if Path(name).is_absolute() or not p.is_relative_to(root.resolve()):
                raise ValueError("paths must be project relative: " + name)
            if name not in hashes:
                hashes[name] = digest(p)
        ident = [shared, start, u, {name: hashes[name] for name in files}]
        key = hashlib.sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()
        rows.append((u, start, key))
        start += u["frames"]
    if not rows:
        raise ValueError("no units")
    return m, rows


def validate(path, m, frames):
    info = pipeline.probe(path)
    if info != dict(width=m["width"], height=m["height"], fps=m["fps"], frames=frames):
        raise ValueError(f"video mismatch: {info}")
    streams = json.loads(capture(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))["streams"]
    if len(streams) != 2:
        raise ValueError("expected exactly two streams")
    v, a = streams
    for stream, codec in [(v, "png"), (a, "pcm_s16le")]:
        if (stream["codec_name"] != codec or int(stream["start_pts"]) != 0 or
                int(stream["duration_ts"]) * Fraction(stream["time_base"]) != Fraction(frames, m["fps"])):
            raise ValueError(f"unexpected {codec} timeline")
    if a["sample_rate"] != "48000" or a["channels"] != 1 or v["pix_fmt"] != "rgb24":
        raise ValueError("stream profile mismatch")
    # The right end duration alone cannot rule out gaps or doubled frames in the middle.
    for selector, stream in [("v:0", v), ("a:0", a)]:
        raw = capture(["ffprobe", "-v", "error", "-select_streams", selector, "-show_packets",
                       "-show_entries", "packet=pts,duration", "-of", "csv=p=0", str(path)])
        end = 0
        for line in raw.splitlines():
            pts, duration = map(int, line.split(",")[:2])
            if pts != end or duration <= 0 or (selector == "v:0" and
                    duration * Fraction(stream["time_base"]) != Fraction(1, m["fps"])):
                raise ValueError(f"{selector} discontinuity at tick {pts}")
            end += duration
        if end != int(stream["duration_ts"]):
            raise ValueError("incomplete packet timeline")


def build(manifest, cache, dest):
    manifest, cache, dest = (p.resolve() for p in (manifest, cache, dest))
    if dest.exists() or dest.suffix.lower() != ".mov":
        raise ValueError("supply a NEW .mov output")
    tic = time.perf_counter()
    m, rows = plan(manifest)
    cache.mkdir(parents=True, exist_ok=True)
    dest.parent.mkdir(parents=True, exist_ok=True)
    args = ["ffmpeg", "-nostdin", "-v", "error", "-filter_complex_threads", "1"]
    log, paths = [], []
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        tmp = Path(temp)
        for u, start, key in rows:
            t = time.perf_counter()
            path = cache / (key + ".mov")
            receipt = cache / (key + ".sha256")
            hit = path.is_file() and receipt.is_file() and receipt.read_text() == digest(path)
            if not hit:
                inputs = []
                for name in u["inputs"]:
                    inputs.extend(["-threads", "1", "-i", str(manifest.parent / name)])
                graph = (manifest.parent / u["graph"]).read_text(encoding="utf-8-sig")
                graph = graph.replace("{start_frame}", str(start)).replace("{frames}", str(u["frames"]))
                out = tmp / "unit.mov"
                subprocess.run(args + inputs + ["-filter_complex", graph, "-map", "[v]", "-map", "[a]",
                    "-fps_mode", "passthrough", "-c:v", "png", "-pix_fmt", "rgb24", "-threads:v", "1",
                    "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1", str(out)], cwd=manifest.parent, check=True)
                validate(out, m, u["frames"])
                out.replace(path)
                saved = tmp / "hash"
                saved.write_text(digest(path))
                saved.replace(receipt)
            log.append(dict(id=u["id"], start=start, end=start+u["frames"], key=key,
                            status="reuse" if hit else "render", seconds=round(time.perf_counter()-t, 4)))
            paths.append(path)
        # List lives in a private child of cache; only hex file names enter FFconcat.
        listing = tmp / "join.txt"
        listing.write_text("".join("file '../" + p.name + "'\n" for p in paths), encoding="ascii")
        with tempfile.TemporaryDirectory(dir=dest.parent) as stage:
            out = Path(stage) / "joined.mov"
            subprocess.run(args + ["-f", "concat", "-safe", "0", "-i", str(listing),
                           "-map", "0:v", "-map", "0:a", "-c", "copy", str(out)], check=True)
            validate(out, m, sum(u["frames"] for u, _, _ in rows))
            os.link(out, dest)  # atomic create, never replace an existing delivery
    return dict(output=dest.name, units=log, seconds=round(time.perf_counter()-tic, 4))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "cache", "output"):
        p.add_argument(name, type=Path)
    ns = p.parse_args()
    print(json.dumps(build(ns.manifest, ns.cache, ns.output), indent=2))
