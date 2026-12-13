import argparse
import json
import subprocess
import time
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw



def compute_rms_and_silences(wav_path: Path, frame_ms: int = 10, silence_db: float = -38.0):
    pcm = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(wav_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
        capture_output=True,
        check=True,
    ).stdout
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    sr = 16000
    step = int(sr * frame_ms / 1000)
    n_frames = len(samples) // step
    trimmed = samples[: n_frames * step].reshape(n_frames, step)
    rms = np.sqrt(np.mean(trimmed ** 2, axis=1) + 1e-12)
    db = 20.0 * np.log10(rms)

    # 找出静音段 (duration >= 0.12s)
    is_sil = db < silence_db
    silences = []
    start = None
    for i, s in enumerate(is_sil):
        if s and start is None:
            start = i
        elif not s and start is not None:
            dur = (i - start) * frame_ms / 1000.0
            if dur >= 0.12:
                seg_db = db[start:i]
                min_idx = start + int(np.argmin(seg_db))
                silences.append({
                    "start": round(start * frame_ms / 1000.0, 3),
                    "end": round(i * frame_ms / 1000.0, 3),
                    "duration": round(dur, 3),
                    "min_db": round(float(seg_db.min()), 2),
                    "valley_t": round(min_idx * frame_ms / 1000.0, 3),
                })
            start = None
    if start is not None:
        dur = (n_frames - start) * frame_ms / 1000.0
        if dur >= 0.12:
            seg_db = db[start:n_frames]
            min_idx = start + int(np.argmin(seg_db))
            silences.append({
                "start": round(start * frame_ms / 1000.0, 3),
                "end": round(n_frames * frame_ms / 1000.0, 3),
                "duration": round(dur, 3),
                "min_db": round(float(seg_db.min()), 2),
                "valley_t": round(min_idx * frame_ms / 1000.0, 3),
            })
    return samples, silences, round(len(samples) / sr, 3)


def run_asr(samples: np.ndarray, prompt: str, model_name: str = "small"):
    t0 = time.time()
    from faster_whisper import WhisperModel
    model = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=8)
    segments, info = model.transcribe(
        samples,
        language="zh",
        beam_size=5,
        word_timestamps=True,
        vad_filter=False,
        condition_on_previous_text=True,
        initial_prompt=prompt,
    )
    rows = []
    for idx, s in enumerate(segments):
        words = []
        if s.words:
            for w in s.words:
                words.append({
                    "word": w.word,
                    "start": round(float(w.start), 3),
                    "end": round(float(w.end), 3),
                    "prob": round(float(w.probability), 3),
                })
        rows.append({
            "id": idx,
            "start": round(float(s.start), 3),
            "end": round(float(s.end), 3),
            "text": s.text.strip(),
            "words": words,
        })
    elapsed = round(time.time() - t0, 2)
    return rows, elapsed, {"language": info.language, "duration": round(float(info.duration), 3)}


def inspect_mov_alpha(mov_path: Path, sample_times: list[float], out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    bboxes = []
    thumbs = []
    for i, t in enumerate(sample_times):
        png_path = out_dir / f"avatar_sample_{i:02d}_{t:.1f}s.png"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(mov_path), "-frames:v", "1", str(png_path)],
            check=True,
        )
        im = Image.open(png_path).convert("RGBA")
        arr = np.array(im)
        alpha = arr[:, :, 3]
        nz = np.argwhere(alpha > 8)
        if len(nz) > 0:
            y0, x0 = int(nz[:, 0].min()), int(nz[:, 1].min())
            y1, x1 = int(nz[:, 0].max()), int(nz[:, 1].max())
            # 统计边缘像素情况
            semi_ratio = float(((alpha > 8) & (alpha < 248)).sum()) / float((alpha > 8).sum())
            bboxes.append({
                "t": t,
                "x0": x0, "y0": y0, "x1": x1, "y1": y1,
                "w": x1 - x0 + 1, "h": y1 - y0 + 1,
                "nonzero_px": int((alpha > 8).sum()),
                "semi_edge_ratio": round(semi_ratio, 4),
            })
        else:
            bboxes.append({"t": t, "empty": True})

        # 合成到棋盘格上做可视化体检缩略图
        w, h = im.size
        checker = Image.new("RGBA", (w, h), (42, 74, 106, 255))
        draw = ImageDraw.Draw(checker)
        step = 40
        for yy in range(0, h, step):
            for xx in range(0, w, step):
                if ((xx // step) + (yy // step)) % 2 == 0:
                    draw.rectangle([xx, yy, xx + step - 1, yy + step - 1], fill=(56, 92, 128, 255))
        comp = Image.alpha_composite(checker, im).convert("RGB")
        if len(nz) > 0:
            d2 = ImageDraw.Draw(comp)
            d2.rectangle([x0, y0, x1, y1], outline=(255, 220, 60), width=4)
        thumbs.append((t, comp.resize((640, 360), Image.Resampling.LANCZOS)))

    # 拼一张 2x2 或 3x2 体检图
    cols = 2
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 640, rows * 360), (20, 20, 20))
    for idx, (t, th) in enumerate(thumbs):
        x = (idx % cols) * 640
        y = (idx // cols) * 360
        sheet.paste(th, (x, y))
        d = ImageDraw.Draw(sheet)
        d.rectangle([x + 6, y + 6, x + 150, y + 32], fill=(0, 0, 0))
        d.text((x + 12, y + 12), f"t={t:.1f}s", fill=(255, 255, 255))
    sheet_path = out_dir / "avatar_alpha_check.jpg"
    sheet.save(sheet_path, quality=92)

    valid = [b for b in bboxes if not b.get("empty")]
    union = None
    if valid:
        ux0 = min(b["x0"] for b in valid)
        uy0 = min(b["y0"] for b in valid)
        ux1 = max(b["x1"] for b in valid)
        uy1 = max(b["y1"] for b in valid)
        union = {"x0": ux0, "y0": uy0, "x1": ux1, "y1": uy1, "w": ux1 - ux0 + 1, "h": uy1 - uy0 + 1}
    return {"samples": bboxes, "union_bbox": union, "sheet": str(sheet_path)}



if __name__ == "__main__":
    p = argparse.ArgumentParser(description="10ms 静音谷底候选；可选词级转写、透明边缘取样")
    p.add_argument("wav", type=Path)
    p.add_argument("directory", type=Path)
    p.add_argument("--mov", type=Path)
    p.add_argument("--model", help="本地 faster-whisper 模型目录或模型名（可能下载）")
    p.add_argument("--prompt", default="")
    a = p.parse_args()
    a.directory.mkdir(parents=True, exist_ok=False)
    pcm, silences, dur = compute_rms_and_silences(a.wav)
    result = dict(duration_sec=dur, silences=silences)
    if a.model:
        result["segments"], result["asr_seconds"], result["info"] = run_asr(pcm, a.prompt, a.model)
    if a.mov:
        result["alpha"] = inspect_mov_alpha(a.mov, [dur*i for i in (.1, .33, .66, .9)], a.directory)
    (a.directory/"analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"{dur}s · {len(silences)} 个候选，请结合前后词人工确认，不自动删音。")
