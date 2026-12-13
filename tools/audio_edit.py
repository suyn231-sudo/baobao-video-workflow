"""等长补录、响度复测。输入为 48kHz 单声道 16-bit PCM。"""
import argparse, json, math, re, struct, subprocess, wave
from pathlib import Path

def run_cmd(cmd: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    if capture:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    return subprocess.run(cmd, check=True)


def load_mono_f32(path: Path) -> tuple[int, list[float]]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    vals = struct.unpack(f"<{len(raw)//2}h", raw)
    return sr, [v / 32768.0 for v in vals]


def rms(arr: list[float]) -> float:
    return math.sqrt(sum(x * x for x in arr) / max(1, len(arr)))


def active_rms(arr: list[float], sr: int, t0: float, t1: float) -> float:
    sl = arr[int(t0 * sr): int(t1 * sr)]
    act = [x for x in sl if abs(x) > 0.025]
    return rms(act) if len(act) > 200 else rms(sl)


def xfade_replace(orig: list[float], sr: int, dst_s: float, dst_e: float, patch: list[float], xfade_ms: float = 20.0) -> list[float]:
    i0 = int(round(dst_s * sr))
    i1 = int(round(dst_e * sr))
    tlen = i1 - i0
    n_xf = int(sr * xfade_ms / 1000.0)
    if len(patch) < tlen:
        pad = tlen - len(patch)
        # 静音留尾部（自然句末呼吸），头部零多余停顿
        patch = patch + [0.0] * pad
    elif len(patch) > tlen:
        ex = len(patch) - tlen
        patch = patch[ex // 2 : ex // 2 + tlen]

    out = list(orig)
    for k in range(tlen):
        if k < n_xf:
            w = 0.5 - 0.5 * math.cos(math.pi * k / max(1, n_xf))
            out[i0 + k] = orig[i0 + k] * (1.0 - w) + patch[k] * w
        elif k >= tlen - n_xf:
            w = 0.5 - 0.5 * math.cos(math.pi * (tlen - 1 - k) / max(1, n_xf))
            out[i0 + k] = orig[i0 + k] * (1.0 - w) + patch[k] * w
        else:
            out[i0 + k] = patch[k]
    return out


def measure_loudness(media_path: Path) -> dict[str, str]:
    r = run_cmd([
        "ffmpeg", "-i", str(media_path),
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=7:print_format=json",
        "-f", "null", "-"
    ], capture=True)
    m = re.search(r"\{[\s\S]*\}", r.stderr)
    if not m:
        raise RuntimeError(f"loudnorm parse failed for {media_path}")
    return json.loads(m.group(0))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="将选好的同长度补录贴回原声，20ms 余弦交叉淡化")
    p.add_argument("original", type=Path)
    p.add_argument("patch", type=Path)
    p.add_argument("start", type=float, help="起点秒数")
    p.add_argument("output", type=Path)
    a = p.parse_args()
    for file in [a.original, a.patch]:
        with wave.open(str(file)) as w:
            if w.getparams()[:3] != (1, 2, 48000):
                p.error("require mono PCM16 at 48 kHz")
    sr, src = load_mono_f32(a.original)
    _, take = load_mono_f32(a.patch)
    end = a.start + len(take) / sr
    if a.start < 0 or end > len(src)/sr or len(take) < 1920:
        p.error("patch outside source or shorter than 40ms")
    out = xfade_replace(src, sr, a.start, end, take)
    with a.output.open("xb") as f, wave.open(f, "wb") as w:
        w.setparams((1, 2, sr, 0, "NONE", "not compressed"))
        w.writeframes(struct.pack(f"<{len(out)}h", *(round(x*32768) for x in out)))
    print(measure_loudness(a.output))
