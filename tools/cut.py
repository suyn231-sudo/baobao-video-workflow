"""编译本地、可信的 CFR 镜头清单；同一工作目录可局改字幕。"""
import argparse
import json
import re
from pathlib import Path

from pipeline import probe
from section_render import build, digest


def stamp(frame,fps):
    ms = round(frame * 1000 / fps)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def compile_shots(story, root):
    cfg = {k:story[k] for k in ("width","height","fps")}
    fps = cfg["fps"]
    if fps not in (24,25,30,50,60) or any(cfg[k]%4 for k in ("width","height")):
        raise ValueError("require 24/25/30/50/60 fps; width & height divisible by four")
    units, subtitles, sources, ranges = [], [], {}, {}
    pos = 0
    for shot in story["shots"]:
        uid, n, src, start = (shot[k] for k in ("id","frames","input","start"))
        if not re.fullmatch(r"[A-Za-z0-9_-]+", uid) or any(x["id"]==uid for x in units):
            raise ValueError("invalid/duplicate shot ID")
        media=(root/src).resolve()
        if not media.is_relative_to(root.resolve()) or media.suffix.lower() not in (".mp4",".mov",".mkv"):
            raise ValueError("use local footage in project")
        if src not in sources:
            sources[src] = (digest(media),probe(media))
        key, info = sources[src]
        if any(info[k]!=cfg[k] for k in cfg) or type(start)!=int or start<0 or type(n)!=int or n<1 or start+n>info["frames"]:
            raise ValueError(f"{uid}: check source range and profile {info}")
        for a,b,sid in ranges.setdefault(key,[]):
            if a<start+n and b>start and not shot.get("repeat_reason"):
                raise ValueError(f"{sid} / {uid}: overlapping source; explain intentional reuse via repeat_reason")
        ranges[key].append((start,start+n,uid))
        video = f"[0:v]trim=start_frame={start}:end_frame={start+n},setpts=PTS-STARTPTS,setsar=1"
        deps=[]
        if shot.get("caption"):
            text=shot["caption"].strip()
            if any(c in text for c in "{}\\\n\r"):
                raise ValueError("use plain single-line text")
            local = uid+".srt"
            (root/local).write_text(f"1\n00:00:00,000 --> {stamp(n,fps)}\n{text}\n",encoding="utf8")
            subtitles.append(f"{len(subtitles)+1}\n{stamp(pos,fps)} --> {stamp(pos+n,fps)}\n{text}\n\n")
            deps.append(local)
            video += f",subtitles={local}:force_style='FontName=Microsoft YaHei,FontSize=19,Bold=1,Outline=1.4,Shadow=0,MarginV=19'"
        graph = uid+".filter"
        (root/graph).write_text(video+f"[v];[1:a]atrim=start_sample={pos*48000//fps}:end_sample={(pos+n)*48000//fps},asetpts=PTS-STARTPTS[a]",encoding="utf8")
        units.append(dict(id=uid,title=shot["title"],frames=n,inputs=[src,"master.wav"],graph=graph,deps=deps))
        pos+=n
    (root/"subtitles.srt").write_text("".join(subtitles),encoding="utf8")
    cfg["units"]=units
    manifest=root/"manifest.json"
    manifest.write_text(json.dumps(cfg,ensure_ascii=False,indent=2), encoding="utf8")
    return manifest


def cut(root, version, cold=False):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",version):
        raise ValueError("invalid version")
    story=json.loads((root/"story.json").read_text(encoding="utf-8-sig"))
    manifest=compile_shots(story,root)
    report=build(manifest,root/(version+"-fresh" if cold else "cache"),root/(version+".mov"))
    (root/(version+".json")).write_text(json.dumps(dict(story=story,**report),ensure_ascii=False,indent=2),encoding="utf8")
    print(" ".join(u["id"]+":"+u["status"] for u in report["units"]))
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("project",type=Path)
    p.add_argument("version")
    p.add_argument("--cold",action="store_true")
    args=p.parse_args()
    cut(args.project,args.version,args.cold)
