"""成片与批注版同一输入；保留全长检测、疑点列表和接缝抽查表。"""
import argparse
import json
import math
import subprocess
from pathlib import Path

from lock import measure_loudnorm
from pipeline import probe, contact_sheet
from probe_window import probe as window


def audit(file, cfg, frames):
    info = probe(file)
    streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
        "-of", "json", str(file)]))["streams"]
    v,a = streams
    l = measure_loudnorm(file)
    seconds = frames/cfg["fps"]
    bars = window(file, 0, seconds)
    if (info != dict(width=cfg["width"],height=cfg["height"],fps=cfg["fps"],frames=frames)
            or v["sample_aspect_ratio"] != "1:1" or a["sample_rate"] != "48000"
            or v["codec_name"] != "h264" or a["codec_name"] != "aac"
            or v["pix_fmt"] != "yuv420p" or v["color_space"] != "bt709"
            or max(abs(float(s["duration"])-seconds) for s in streams) > 1/cfg["fps"]
            or not math.isfinite(float(l["input_i"])) or float(l["input_i"]) < -60):
        raise ValueError(f"规格、时长或音量异常：{file} {info} {l}")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(file),"-f","null","-"],check=True)
    return dict(**info, seconds=seconds, audio_seconds=float(a["duration"]), lufs=float(l["input_i"]),
                peak_dbtp=float(l["input_tp"]), sar=v["sample_aspect_ratio"], bars=bars)


def deliver(source, cfg, directory, audio=None, avatar=None):
    directory.mkdir(parents=True, exist_ok=False)
    frames = sum(u["frames"] for u in cfg["units"])
    main, preview = directory/"master.mp4", directory/"preview.mp4"
    args = ["ffmpeg","-nostdin","-n","-v","error","-i",str(source)]
    if audio:
        args += ["-i",str(audio)]
    if avatar:
        args += ["-i",str(avatar)]
    video = f"[0:v][{2 if audio else 1}:v]overlay=W-w:H-h:format=auto:shortest=1," if avatar else "[0:v]"
    graph = video+"scale=out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p,split[hi][lo];[lo]scale=iw/2:ih/2,setsar=1[small]"
    args += ["-filter_complex",graph]
    for output, v, crf in [(main,"[hi]","17"),(preview,"[small]","26")]:
        args += ["-map",v,"-map","1:a:0" if audio else "0:a:0","-map_metadata","-1","-map_chapters","-1",
                 "-c:v","libx264","-crf",crf,"-preset","medium","-pix_fmt","yuv420p","-colorspace","bt709",
                 "-color_primaries","bt709","-color_trc","bt709","-c:a","aac","-b:a","192k",
                 "-ar","48000","-ac","2","-movflags","+faststart",str(output)]
    subprocess.run(args, check=True)
    report = dict(master=audit(main,cfg,frames),preview=audit(preview,
        {**cfg,"width":cfg["width"]//2,"height":cfg["height"]//2},frames))
    cuts, chapters, n = [], [], 0
    for unit in cfg["units"]:
        if n:
            cuts.append(n)
        sec=n/cfg["fps"]
        chapters.append(f"{int(sec//60):02}:{sec%60:06.3f}  {unit.get('title',unit['id'])}")
        n += unit["frames"]
    report["suspect_frames"] = contact_sheet(main,dict(fps=cfg["fps"],frames=n),cuts,directory/"cuts.png")
    (directory/"chapters.txt").write_text("\n".join(chapters)+"\n",encoding="utf8")
    (directory/"qa.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(f"请复看 {directory} 的 cuts.png、qa.json 和两版实片；黑场、裁切、音量与空帧提示需人工裁决。")
    return report


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for name in ("manifest","source","new_directory"):
        p.add_argument(name,type=Path)
    p.add_argument("--audio", type=Path)
    p.add_argument("--avatar", type=Path)
    a=p.parse_args()
    deliver(a.source,json.loads(a.manifest.read_text(encoding="utf-8-sig")),a.new_directory,a.audio,a.avatar)
