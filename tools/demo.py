"""从原始代码运行样片，不读 sample/preview.mp4。"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from cut import cut
from deliver import deliver
from lock import apply_two_pass_loudnorm
from pipeline import ROOT, REMOTION, ENTRY, render, typecheck
from score import score
from section_render import digest


def fingerprints(path, audio=False):
    args = ["-map","0:a","-f","s16le"] if audio else [
        "-map","0:v","-pix_fmt","rgb24","-f","framemd5"]
    data = subprocess.check_output(["ffmpeg","-v","error","-i",str(path),*args,"-"])
    if audio:
        return hashlib.sha256(data).hexdigest()
    return [r.split(",")[-1].strip() for r in data.decode().splitlines() if not r.startswith("#")]


def compare(root):
    v = [fingerprints(root/(s+".mov")) for s in ("v1","v2","cold")]
    pcm = [fingerprints(root/(s+".mov"),True) for s in ("v1","v2","cold")]
    diff = [i for i,(a,b) in enumerate(zip(*v[:2])) if a!=b]
    if (v[1]!=v[2] or any(len(x)!=480 for x in v) or len(set(pcm))!=1 or
            not diff or min(diff)<150 or max(diff)>=294 or len(set(v[1]))<60):
        raise ValueError("incremental video/audio check failed")
    return dict(changed_range=[min(diff),max(diff)], changed=len(diff), unchanged=480-len(diff),
                distinct_frames=len(set(v[1])), cold_match=True, pcm_sha256=pcm[0])


def run(root):
    root.mkdir(parents=True,exist_ok=False)
    typecheck()
    score(root/"take.wav")
    apply_two_pass_loudnorm(root/"take.wav",root/"mix.wav")
    subprocess.run(["ffmpeg","-v","error","-i",str(root/"mix.wav"),"-ac","1","-c:a","pcm_s16le",
                    str(root/"master.wav")],check=True)
    render("Jump",root/"plate.mp4",["--crf=16","--concurrency=2"])
    for name in ["Wide","Tall","Classic"]:
        subprocess.run(["node",REMOTION,"still",ENTRY,name,str(root/(name+".png")),"--log=error"],
                       cwd=ROOT,check=True)
    story=json.loads((ROOT/"sample/story.json").read_text(encoding="utf8"))
    def save():
        (root/"story.json").write_text(json.dumps(story,ensure_ascii=False,indent=2), encoding="utf8")
    final = story["shots"][1]["caption"]
    story["shots"][1]["caption"]="第三次落地，我才想起来把镜头往左转一点。"
    save()
    before=cut(root,"v1")
    story["shots"][1]["caption"]=final
    save()
    local=cut(root,"v2")
    cold=cut(root,"cold",True)
    if [u["status"] for u in local["units"]] != ["reuse","render","reuse"]:
        raise ValueError("unexpected cache scope")
    checks=compare(root)
    cfg=json.loads((root/"manifest.json").read_text(encoding="utf8"))
    qa=deliver(root/"v2.mov",cfg,root/"delivery",root/"mix.wav")
    report=dict(baseline=before,local=local,cold=cold,checks=checks,qa=qa,
                preview_sha256=digest(root/"delivery/preview.mp4"))
    (root/"evidence.json").write_text(json.dumps(report,indent=2), encoding="utf8")
    print(checks)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path,nargs="?",default=Path("out/demo"))
    run(p.parse_args().directory.resolve())
