"""由剪辑表同步锁定人声与可选透明角色。"""
import argparse, json, math, re, subprocess, time
from pathlib import Path

FPS = 60

def run_cmd(cmd: list[str], capture: bool = False) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, capture_output=capture, text=capture, encoding="utf-8" if capture else None)
    if res.returncode != 0:
        err = res.stderr if capture else ""
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd[:8])}...\n{err}")
    return res


def spring_overshoot(u: float, start_scale: float = 0.72, overshoot: float = 1.07) -> float:
    """平滑 Q 弹回弹曲线 (u in [0, 1]): start_scale -> overshoot -> 1.00"""
    u = max(0.0, min(1.0, u))
    if u < 0.65:
        p = u / 0.65
        e = 1.0 - (1.0 - p) ** 3
        return start_scale + (overshoot - start_scale) * e
    else:
        p = (u - 0.65) / 0.35
        e = 0.5 - 0.5 * math.cos(math.pi * p)
        return overshoot + (1.0 - overshoot) * e


def quantize_segments(segments: list[dict], fps: int = FPS) -> list[dict]:
    out = []
    cur_frame = 0
    for idx, seg in enumerate(segments):
        f0 = int(round(seg["start"] * fps))
        f1 = int(round(seg["end"] * fps))
        if f0 < 0 or f1 <= f0:
            raise ValueError("invalid source range")
        nf = f1 - f0
        item = {
            "idx": idx,
            "src_f0": f0, "src_f1": f1,
            "src_start": f0 / fps, "src_end": f1 / fps,
            "n_frames": nf, "dur": nf / fps,
            "out_f0": cur_frame, "out_f1": cur_frame + nf,
            "out_start": cur_frame / fps, "out_end": (cur_frame + nf) / fps,
            "label": seg.get("label", f"seg_{idx:02d}"),
        }
        for k in ("source_mov", "source_wav", "avatar_crop", "pre_gain_db", "fade_ms"):
            if k in seg:
                item[k] = seg[k]
        out.append(item)
        cur_frame += nf
    return out


def measure_loudnorm(audio_path: Path, target_i: float = -16.0, target_tp: float = -1.5, target_lra: float = 9.0) -> dict:
    cmd = [
        "ffmpeg", "-v", "info", "-i", str(audio_path),
        "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
        "-f", "null", "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.S)
    if not matches:
        raise RuntimeError(f"loudnorm measure failed for {audio_path}:\n{res.stderr[-800:]}")
    return json.loads(matches[-1])


def apply_two_pass_loudnorm(src_wav: Path, dst_wav: Path, target_i: float = -16.0, target_tp: float = -1.5, target_lra: float = 9.0, pre_filter: str = "") -> dict:
    tmp = dst_wav.with_name(dst_wav.stem + "_pre.wav")
    if pre_filter:
        run_cmd(["ffmpeg", "-y", "-v", "error", "-i", str(src_wav), "-af", pre_filter, "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(tmp)])
        meas_in = tmp
    else:
        meas_in = src_wav

    m = measure_loudnorm(meas_in, target_i, target_tp, target_lra)
    ln = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
        f"offset={m['target_offset']}:linear=true:print_format=summary"
    )
    run_cmd(["ffmpeg", "-y", "-v", "error", "-i", str(meas_in), "-af", ln, "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(dst_wav)])
    if pre_filter and tmp.exists():
        tmp.unlink()
    post = measure_loudnorm(dst_wav, target_i, target_tp, target_lra)
    return {"before": m, "after": post}


def build_locked_voice_and_avatar(cfg: dict, qsegs: list[dict], work_dir: Path) -> tuple[Path, Path | None, dict]:
    t0 = time.time()
    default_wav = Path(cfg["source_wav"])
    default_mov = Path(cfg.get("source_mov", "."))
    default_crop = cfg.get("avatar", {}).get("crop", dict(w=2, h=2))
    target_h = int(cfg.get("avatar", {}).get("target_height", 2))
    target_w = int(round(default_crop["w"] * (target_h / default_crop["h"])))
    if target_w % 2 == 1:
        target_w += 1
    if target_h % 2 == 1:
        target_h += 1

    # 支持分段补录
    wav_inputs = []
    wav_idx_map = {}
    for s in qsegs:
        wp = str(Path(s.get("source_wav", default_wav)))
        if wp not in wav_idx_map:
            wav_idx_map[wp] = len(wav_inputs)
            wav_inputs.append(wp)

    a_parts, a_labels = [], []
    for s in qsegs:
        lbl = f"a{s['idx']}"
        w_in = wav_idx_map[str(Path(s.get("source_wav", default_wav)))]
        fade_sec = float(s.get("fade_ms", 10.0)) / 1000.0
        fade = min(fade_sec, s["dur"] * 0.25)
        fade_out_st = max(0.0, s["dur"] - fade)
        pre_g = float(s.get("pre_gain_db", 0.0))
        g_flt = f",volume={pre_g:.2f}dB" if abs(pre_g) > 0.01 else ""
        a_parts.append(
            f"[{w_in}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"atrim=start={s['src_start']:.6f}:duration={s['dur']:.6f},"
            f"asetpts=PTS-STARTPTS{g_flt},"
            f"afade=t=in:st=0:d={fade:.6f},"
            f"afade=t=out:st={fade_out_st:.6f}:d={fade:.6f}[{lbl}]"
        )
        a_labels.append(f"[{lbl}]")
    fc_a = ";".join(a_parts) + f";{''.join(a_labels)}concat=n={len(qsegs)}:v=0:a=1[aout]"
    voice_cut = work_dir / "voice_cut_raw.wav"
    a_cmd = ["ffmpeg", "-y", "-v", "error"]
    for wp in wav_inputs:
        a_cmd.extend(["-i", wp])
    a_cmd.extend([
        "-filter_complex", fc_a, "-map", "[aout]",
        "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(voice_cut),
    ])
    run_cmd(a_cmd)

    voice_proc = work_dir / "voice_processed_16lufs.wav"
    pre_parts = [
        "highpass=f=80:poles=2",
        "afftdn=nr=7:nf=-42:tn=1",
        "acompressor=threshold=-20dB:ratio=2.2:attack=10:release=120:makeup=2",
    ]
    for bd in cfg.get("breath_ducks", []):
        pre_parts.append(f"volume={float(bd.get('db', -7.5)):.1f}dB:enable='between(t,{float(bd['start']):.3f},{float(bd['end']):.3f})'")
    voice_ln = apply_two_pass_loudnorm(voice_cut, voice_proc, target_i=-16.0, target_tp=-1.5, target_lra=8.0, pre_filter=",".join(pre_parts))

    if not cfg.get("source_mov"):
        return voice_proc, None, {"voice_lufs_after": voice_ln["after"]["input_i"],
                                  "voice_tp_after": voice_ln["after"]["input_tp"]}
    seg_movs = []
    for s in qsegs:
        seg_mov = work_dir / f"avatar_seg_{s['idx']:02d}.mov"
        src_mov = Path(s.get("source_mov", default_mov))
        acrop = s.get("avatar_crop", default_crop)
        crop_vf = (
            f"crop={acrop['w']}:{acrop['h']}:{acrop['x']}:{acrop['y']},"
            f"format=rgba,premultiply=inplace=1,"
            f"scale={target_w}:{target_h}:flags=lanczos,"
            f"unpremultiply=inplace=1,format=rgba,setpts=PTS-STARTPTS"
        )
        s_pre = max(0.0, s["src_start"] - 0.5)
        s_off = s["src_start"] - s_pre
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{s_pre:.6f}", "-i", str(src_mov),
            "-ss", f"{s_off:.6f}",
            "-an", "-frames:v", str(s["n_frames"]),
            "-vf", crop_vf, "-r", str(FPS),
            "-c:v", "qtrle", "-pix_fmt", "argb", str(seg_mov),
        ])
        seg_movs.append(seg_mov)

    concat_list = work_dir / "avatar_concat.txt"
    concat_list.write_text("\n".join(f"file '{p.name}'" for p in seg_movs), encoding="utf-8")
    avatar_mov = work_dir / "avatar_locked_60fps.mov"
    run_cmd(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(avatar_mov)])

    return voice_proc, avatar_mov, {
        "voice_lufs_after": voice_ln["after"]["input_i"],
        "voice_tp_after": voice_ln["after"]["input_tp"],
        "avatar_size": [target_w, target_h],
        "total_frames": sum(s["n_frames"] for s in qsegs),
        "total_dur": sum(s["n_frames"] for s in qsegs) / FPS,
        "elapsed_sec": round(time.time() - t0, 2),
    }


def lock(cfg, work):
    from pipeline import probe
    q = quantize_segments(cfg["edit_segments"])
    if not q:
        raise ValueError("empty edit list")
    work.mkdir(parents=True, exist_ok=False)
    for mov in {s.get("source_mov", cfg.get("source_mov")) for s in q} - {None}:
        if not cfg.get("source_mov"):
            raise ValueError("set source_mov and avatar for the whole edit")
        stream = json.loads(run_cmd(["ffprobe","-v","error","-select_streams","v:0",
            "-show_streams","-of","json",str(mov)], True).stdout)["streams"][0]
        if stream["pix_fmt"] not in ("rgba","argb","bgra","abgr") and not stream["pix_fmt"].startswith(("yuva","gbrap")):
            raise ValueError("expected an alpha stream")
    voice, avatar, stats = build_locked_voice_and_avatar(cfg, q, work)
    total = q[-1]["out_f1"]
    for wav in [work / "voice_cut_raw.wav", voice]:
        n = int(run_cmd(["ffprobe","-v","error","-show_entries","stream=duration_ts",
                         "-of","csv=p=0",str(wav)], True).stdout)
        if n != total * 800:
            raise ValueError(f"{wav.name}: {n} samples instead of {total*800}")
    if avatar:
        v = probe(avatar)
        if v["frames"] != total or v["fps"] != FPS:
            raise ValueError(f"avatar timeline mismatch: {v}")
    (work/"locked.json").write_text(json.dumps(dict(fps=FPS, frames=total, segments=q,
        stats=stats, voice=voice.name, avatar=avatar.name if avatar else None),
        ensure_ascii=False, indent=2), encoding="utf8")
    return voice, avatar


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("config", type=Path)
    p.add_argument("new_directory", type=Path)
    a = p.parse_args()
    lock(json.loads(a.config.read_text(encoding="utf-8-sig")), a.new_directory.resolve())
