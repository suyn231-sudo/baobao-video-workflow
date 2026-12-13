"""Create a fresh disposable four-unit project; validate real decoded output."""
import argparse
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import wave
from pathlib import Path

from section_render import build, capture, plan


def fixture(root):
    root.mkdir(parents=True, exist_ok=False)
    for i, name in enumerate("ABC"):
        (root/f"{name}.ppm").write_bytes(b"P6\n128 72\n255\n" + bytes([40+i*50, 20, 180])*9216)
    pcm = b"".join(struct.pack("<h", round(4000*math.sin(i*2*math.pi*391/48000)))
                   for i in range(96*2000))
    with wave.open(str(root/"master.wav"), "wb") as wav:
        wav.setparams((1, 2, 48000, 0, "NONE", "not compressed"))
        wav.writeframes(pcm)
    (root/"caption.txt").write_text("B", encoding="ascii")
    fonts = [Path(os.environ.get("WINDIR","/nonexistent"))/"Fonts/arial.ttf",
             Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")]
    shutil.copyfile(next(f for f in fonts if f.is_file()), root/"fixture.ttf")
    units = []
    for uid, n, inputs in [("A",30,["A"]), ("A-B",12,["A","B"]), ("B",24,["B"]), ("C",30,["C"])]:
        def still(i):
            return f"[{i}:v]loop=loop=-1:size=1:start=0,setpts=N/(24*TB),fps=24,trim=end_frame={n},setpts=PTS-STARTPTS"
        if uid == "A-B":
            # Independent boundary window reading both neighbouring assets.
            v = (still(0)+"[l];"+still(1)+"[r];[l][r]blend=all_expr='A*(1-N/12)+B*N/12'")
        else:
            v = still(0)
        if uid == "B":
            v += ",drawtext=fontfile=fixture.ttf:textfile=caption.txt:fontsize=18:x=10:y=10:fontcolor=white"
        start = sum(x["frames"] for x in units)
        graph = (v+f"[v];[{len(inputs)}:a]atrim=start_sample={start*2000}:end_sample={(start+n)*2000},asetpts=PTS-STARTPTS[a]")
        (root/f"{uid}.filter").write_text(graph, encoding="ascii")
        units.append(dict(id=uid, frames=n, inputs=[x+".ppm" for x in inputs]+["master.wav"],
                          graph=uid+".filter", deps=["caption.txt","fixture.ttf"] if uid == "B" else []))
    manifest = root/"manifest.json"
    manifest.write_text(json.dumps(dict(width=128,height=72,fps=24,units=units),indent=2))
    return manifest, pcm


def decode(path, audio=False):
    args = ["-map","0:a","-f","s16le"] if audio else ["-map","0:v","-threads","1","-pix_fmt","rgb24","-f","rawvideo"]
    return subprocess.check_output(["ffmpeg","-v","error","-i",str(path),*args,"-"])


def run(root):
    m, expected_audio = fixture(root)
    before = build(m,root/"cache",root/"base.mov")
    def keys():
        return {u["id"]:k for u,_,k in plan(m)[1]}
    base = keys()
    matrix = {}
    for name, wanted in [("A.ppm",["A","A-B"]),("caption.txt",["B"]),("A-B.filter",["A-B"]),
                          ("master.wav",["A","A-B","B","C"])]:
        p = root/name
        b = p.read_bytes()
        p.write_bytes(b+b" ")
        matrix[name] = [id for id,k in keys().items() if k != base[id]]
        assert matrix[name] == wanted
        p.write_bytes(b)
    b_file = root/"B.ppm"
    b_file.write_bytes(b_file.read_bytes().replace(bytes([90,20,180]),bytes([220,130,8])))
    changed = build(m,root/"cache",root/"local.mov")
    assert [s["id"] for s in changed["units"] if s["status"]=="render"] == ["A-B","B"]
    cold = build(m,root/"clean-cache",root/"cold.mov")
    videos = [decode(root/(x+".mov")) for x in ("base","local","cold")]
    assert videos[1] == videos[2]
    size = 128*72*3
    assert all(len(v)==size*96 for v in videos)
    diff = [i for i in range(96) if videos[0][i*size:(i+1)*size] != videos[1][i*size:(i+1)*size]]
    assert diff and min(diff)>=30 and max(diff)<66 and any(i<42 for i in diff)
    for name in ("base","local","cold"):
        path = root/(name+".mov")
        assert decode(path,True) == expected_audio
        pts = json.loads(capture(["ffprobe","-v","error","-select_streams","v:0","-show_frames",
            "-show_entries","frame=best_effort_timestamp_time","-of","json",str(path)]))["frames"]
        assert all(abs(float(f["best_effort_timestamp_time"])-i/24)<0.000001 for i,f in enumerate(pts))
        # Audio packet timestamps and all decoded samples (including joins) match the master.
        packets = json.loads(capture(["ffprobe","-v","error","-select_streams","a:0","-show_packets",
            "-show_entries","packet=pts,duration","-of","json",str(path)]))["packets"]
        samples=0
        for pkt in packets:
            assert pkt["pts"] == samples
            samples+=pkt["duration"]
        assert samples==192000
    return dict(baseline=before,local=changed,cold_control=cold,planned_invalidations=matrix,
        changed_frame_range=[min(diff),max(diff)],changed_frames=len(diff),unaffected_exact=96-len(diff),
        join_frames=[30,42,66],frames=96,pcm_samples=192000,all_pts_continuous=True,
        decoded_local_equals_cold=True,pcm_sha256=hashlib.sha256(expected_audio).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("new_directory",type=Path)
    ns=p.parse_args()
    report=run(ns.new_directory)
    (ns.new_directory/"evidence.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
