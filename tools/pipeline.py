"""口播工坊：align / preview / final / alpha，参见 docs/工坊.md。"""
import argparse
import csv
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIN = ROOT / "node_modules"
REMOTION = str(BIN / "@remotion/cli/remotion-cli.js")
TSC = str(BIN / "typescript/bin/tsc")
ENTRY = "src/index.ts"
LOG = ROOT / "tools" / "render_log.csv"


def run(cmd, **kw):
    print(">", cmd[0], file=sys.stderr, flush=True)
    return subprocess.run(cmd, cwd=ROOT, **kw)


def typecheck():
    t = time.time()
    r = run(["node", TSC, "--noEmit"])
    if r.returncode:
        sys.exit("类型检查失败，先修代码再渲染。")
    print(f"类型检查通过 {time.time() - t:.0f}s")


def comp_info(comp):
    out = run(["node", REMOTION, "compositions", ENTRY], capture_output=True, text=True, encoding="utf-8").stdout
    m = re.search(rf"^{re.escape(comp)}\s+(\d+)\s+(\d+)x(\d+)\s+(\d+)", out, re.M)
    if not m:
        sys.exit(f"找不到合成 {comp}")
    fps, w, h, n = map(int, m.groups())
    return dict(fps=fps, width=w, height=h, frames=n)


def render(comp, out, extra):
    out.parent.mkdir(parents=True, exist_ok=True)
    t = time.time()
    r = run(["node", REMOTION, "render", ENTRY, comp, str(out), "--log=error", *extra])
    if r.returncode:
        sys.exit("渲染失败。")
    return time.time() - t


def probe(path):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
               "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames",
               "-of", "json", str(path)], capture_output=True, text=True).stdout
    s = json.loads(out)["streams"][0]
    num, den = map(int, s["r_frame_rate"].split("/"))
    return dict(width=s["width"], height=s["height"], fps=num / den, frames=int(s["nb_read_frames"]))


def log_time(mode, comp, info, seconds, path):
    new = not LOG.exists()
    with LOG.open("a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["时间", "模式", "合成", "帧数", "渲染秒", "每百帧秒", "文件"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), mode, comp, info["frames"],
                    f"{seconds:.0f}", f"{seconds / info['frames'] * 100:.1f}", path.name])


def contact_sheet(video, info, cuts, out):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    fps, n = info["fps"], info["frames"]
    tw, th = 384, 216
    want = set(range(0, n, fps)) | {n - 1}
    for c in cuts:
        want |= {f for f in (c - 3, c, c + 3) if 0 <= f < n}

    # 逐帧读小图：算边缘能量找“几乎只剩背景”的帧，同时留下要上表的帧
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"scale={tw}:{th}",
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    energy, kept, i = [], {}, 0
    size = tw * th * 3
    while True:
        buf = proc.stdout.read(size)
        if len(buf) < size:
            break
        img = np.frombuffer(buf, np.uint8).reshape(th, tw, 3)
        g = img.mean(axis=2)
        energy.append(float(np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean()))
        if i in want:
            kept[i] = img
        i += 1
    if proc.wait() or i != n:
        raise ValueError(f"decoded {i} frames; expected {n}")

    e = np.array(energy)
    floor = float(np.median(e)) * 0.35
    empty = [f for f in range(len(e)) if e[f] < floor]
    # 连续空帧只报区间
    spans = []
    for f in empty:
        if spans and f == spans[-1][1] + 1:
            spans[-1][1] = f
        else:
            spans.append([f, f])
    for a, b in spans:
        want |= {a, b}

    for f in sorted(want - kept.keys()):
        buf = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(f / fps), "-i", str(video),
            "-vf", f"scale={tw}:{th}", "-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-"])
        kept[f] = np.frombuffer(buf,np.uint8).reshape(th,tw,3)
    frames = sorted(f for f in want if f in kept)
    cols = 6
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * (th + 22)), (30, 30, 30))
    try:
        font = ImageFont.truetype("msyh.ttc", 15)
    except OSError:
        font = ImageFont.load_default()
    cutset = {c for c in cuts}
    emptyset = set(empty)
    d = ImageDraw.Draw(sheet)
    for k, f in enumerate(frames):
        x, y = (k % cols) * tw, (k // cols) * (th + 22)
        sheet.paste(Image.fromarray(kept[f]), (x, y + 22))
        tag = " 疑似空帧" if f in emptyset else (" 换场" if any(abs(f - c) <= 3 for c in cutset) else "")
        color = (255, 90, 90) if f in emptyset else ((255, 210, 90) if tag else (220, 220, 220))
        d.text((x + 6, y + 2), f"f{f}  {f / fps:.2f}s{tag}", fill=color, font=font)
    sheet.save(out)
    return spans


def cmd_preview(a):
    typecheck()
    info = comp_info(a.comp)
    out = ROOT / "out" / "_preview" / f"{a.comp}_preview_{datetime.now():%Y%m%d_%H%M%S_%f}.mp4"
    sec = render(a.comp, out, ["--scale=0.5", "--crf=30", f"--concurrency={a.concurrency}"])
    log_time("preview", a.comp, info, sec, out)
    cuts = [int(c) for c in a.cuts.split(",") if c.strip()] if a.cuts else []
    sheet = out.with_name(out.stem + "_抽查表.png")
    spans = contact_sheet(out, info, cuts, sheet)
    print(f"\n预览完成：{out}\n渲染 {sec:.0f}s，{info['frames']} 帧")
    print(f"抽查表：{sheet}")
    if spans:
        print("疑似空帧（只剩背景或几乎没有内容，需人工看）：" +
              "，".join(f"f{x}" if x == y else f"f{x}-f{y}" for x, y in spans))
    else:
        print("没有检出疑似空帧。")
    print("注意：抽查表是静帧检查，节奏仍要按真实速度看一遍。")


def cmd_final(a):
    typecheck()
    info = comp_info(a.comp)
    name = a.name or a.comp
    out = ROOT / "out" / f"{name}_{datetime.now():%Y%m%d_%H%M%S_%f}.mp4"
    sec = render(a.comp, out, ["--crf=16", f"--concurrency={a.concurrency}"])
    log_time("final", a.comp, info, sec, out)
    p = probe(out)
    ok = (p["width"], p["height"], round(p["fps"]), p["frames"]) == \
         (info["width"], info["height"], info["fps"], info["frames"])
    print(f"\n出片：{out}")
    print(f"{p['width']}x{p['height']} {p['fps']:g}fps {p['frames']}帧 "
          f"{p['frames'] / p['fps']:.2f}s {out.stat().st_size / 1e6:.1f}MB，渲染 {sec:.0f}s")
    print("规格核对：" + ("一致" if ok else f"不一致！合成应为 {info}"))
    if not ok:
        sys.exit(1)


def cmd_alpha(a):
    typecheck()
    info = comp_info(a.comp)
    name = a.name or a.comp
    out = ROOT / "out" / f"{name}_透明_{datetime.now():%Y%m%d_%H%M%S_%f}.mov"
    extra = ["--codec=prores", "--prores-profile=4444", "--pixel-format=yuva444p10le",
             "--image-format=png", f"--concurrency={a.concurrency}"]
    first, last = 0, info["frames"] - 1
    if a.frames:
        first, last = map(int, a.frames.split("-"))
        extra.append(f"--frames={first}-{last}")
    sec = render(a.comp, out, extra)
    n = last - first + 1
    log_time("alpha", a.comp, {**info, "frames": n}, sec, out)
    pix = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=pix_fmt",
               "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout.strip()
    # 叠到蓝底上抽 8 帧：蓝底必须和合成同帧率，否则帧号对不上
    picks = [round(i * (n - 1) / 7) for i in range(8)]
    sel = "+".join(f"eq(n\\,{p})" for p in picks)
    check = ROOT / "out" / "_preview" / (out.stem + "_检查.png")
    check.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"color=c=0x2a4a6a:s={info['width']}x{info['height']}:r={info['fps']}:d={n / info['fps'] + 1}",
         "-i", str(out), "-filter_complex",
         f"[0][1]overlay=shortest=1,select='{sel}',scale=640:-1,tile=4x2", "-frames:v", "1", str(check)], check=True)
    print(f"\n透明出片：{out}\n{n} 帧 {n / info['fps']:.2f}s，渲染 {sec:.0f}s，像素格式 {pix}")
    print(f"蓝底检查图（帧 {picks}，相对起始帧）：{check}")
    if probe(out)["frames"] != n:
        sys.exit("透明片帧数不一致")
    if not pix.startswith("yuva"):
        sys.exit("没有 Alpha 通道！")


def cmd_align(a):
    from faster_whisper import WhisperModel
    audio = Path(a.audio)
    import numpy as np
    model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=8)
    # 用 ffmpeg 解码成 16k 单声道，避开 faster-whisper 自带 av 库的版本兼容问题
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(audio), "-ac", "1", "-ar", "16000",
                          "-f", "s16le", "-"], capture_output=True, check=True).stdout
    wav = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
    segs, _ = model.transcribe(wav, language="zh", beam_size=5, word_timestamps=True,
                               initial_prompt=a.prompt or None)
    rows, fps = [], a.fps
    for s in segs:
        words = [{"text": w.word, "start": round(w.start, 3), "end": round(w.end, 3),
                  "frame": round(w.start * fps)} for w in s.words]
        rows.append({"text": s.text, "start": round(s.start, 3), "end": round(s.end, 3),
                     "frames": [round(s.start * fps), round(s.end * fps)], "words": words})
        print(f"{s.start:6.2f}-{s.end:6.2f}s  f{round(s.start * fps):>4}-f{round(s.end * fps):<4} {s.text}")
    out = audio.with_name(audio.stem + "_时间轴.json")

    # 给零件库 cues() 用的逐词时间
    name = a.name or re.sub(r"\W+", "_", audio.stem, flags=re.A).strip("_") or "voice"
    ts = ROOT / "src" / "timing" / f"{name}.ts"
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or ts.exists() or out.exists():
        sys.exit("请换新音频文件名和未用过的英文时间轴名。")
    ts.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    words = [{"text": w["text"].strip(), "start": w["start"], "end": w["end"]} for r in rows for w in r["words"]]
    ts.write_text("import type {Word} from '../kit';\n\n// 由 tools/pipeline.py align 生成，勿手改；专名以定稿为准\n"
                  f"export const WORDS: Word[] = {json.dumps(words, ensure_ascii=False)};\n", encoding="utf-8")
    print("\n字 帧号速查（挑 at() 关键词照这里的字，不照文案；转写常把专名听成别的字）：")
    print(" | ".join(f"{w['text']} {round(w['start'] * fps)}" for w in words))
    print(f"\n时间轴：{out}\n零件库用：{ts}（import {{WORDS}} from './timing/{name}'）")
    print("注意：专名和数字以定稿为准，转写只用来取时间。")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("preview")
    p.add_argument("comp")
    p.add_argument("--cuts", help="换场帧号，逗号分隔；抽查表会加看前后各3帧")
    p.add_argument("--concurrency", type=int, default=6)
    p.set_defaults(fn=cmd_preview)
    f = sub.add_parser("final")
    f.add_argument("comp")
    f.add_argument("--name", help="成片文件名前缀，自动加时间戳不覆盖旧版")
    f.add_argument("--concurrency", type=int, default=4)
    f.set_defaults(fn=cmd_final)
    t = sub.add_parser("alpha")
    t.add_argument("comp")
    t.add_argument("--name", help="文件名前缀，输出 <name>_透明_<时间戳>.mov")
    t.add_argument("--frames", help="只导一段，如 0-509")
    t.add_argument("--concurrency", type=int, default=4)
    t.set_defaults(fn=cmd_alpha)
    al = sub.add_parser("align")
    al.add_argument("audio")
    al.add_argument("--prompt", help="专名提示，如：地名与道具名")
    al.add_argument("--model", default="small")
    al.add_argument("--fps", type=int, default=30)
    al.add_argument("--name", help="生成 src/timing/<name>.ts，建议用英文，如 xunyou")
    al.set_defaults(fn=cmd_align)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
