import argparse, json, math, subprocess, time
from pathlib import Path

import numpy as np

from lock import apply_two_pass_loudnorm, measure_loudnorm, run_cmd


def build_audio_mix(cfg: dict, voice_wav: Path, total_dur: float, work_dir: Path) -> tuple[Path, dict]:
    t0 = time.time()
    inputs = ["-i", str(voice_wav)]
    filter_parts = [f"[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad=whole_dur={total_dur:.6f}[v0]"]
    mix_labels = ["[v0]"]
    idx = 1
    bgm_audit = []

    for i, bgm in enumerate(cfg.get("bgm_cues", [])):
        src_start = float(bgm.get("src_start", 0.0))
        out_start = float(bgm["out_start"])
        out_end = float(bgm["out_end"])
        dur = max(0.05, out_end - out_start)
        fade_in = float(bgm.get("fade_in", 0.30))
        fade_out = float(bgm.get("fade_out", 0.15))
        delay_ms = int(round(out_start * 1000))
        lbl = f"bgm{i}"

        if bgm.get("normalize_lufs") is not None:
            # 科学 BGM 预处理：截取 -> 两遍 loudnorm 归一到基准 LUFS -> 温和人声口袋 EQ -> 精确衰减到目标铺底响度
            base_lufs = float(bgm["normalize_lufs"])
            rel_gain_db = float(bgm.get("rel_gain_db", -10.5))
            raw_seg = work_dir / f"bgm_seg_{i}_raw.wav"
            norm_seg = work_dir / f"bgm_seg_{i}_norm.wav"
            final_seg = work_dir / f"bgm_seg_{i}_bed.wav"
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-i", bgm["src"],
                "-af", f"aresample=48000,aformat=channel_layouts=stereo,atrim=start={src_start:.4f}:duration={dur:.4f},asetpts=PTS-STARTPTS",
                "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(raw_seg),
            ])
            apply_two_pass_loudnorm(raw_seg, norm_seg, target_i=base_lufs, target_tp=-2.0, target_lra=9.0)
            eq_chain = []
            if bgm.get("vocal_pocket_eq", True):
                # 在 1.2kHz-3.2kHz 女声核心频段轻挖 -3.0dB，保留低频弹跳与高频清脆
                eq_chain.append("equalizer=f=2200:t=q:w=1.1:g=-3.0")
            fade_curve = bgm.get("fade_curve", "hsin")
            if fade_in > 0:
                eq_chain.append(f"afade=t=in:st=0:d={min(fade_in, dur/2):.4f}:curve={fade_curve}")
            if fade_out > 0:
                eq_chain.append(f"afade=t=out:st={max(0.0, dur - fade_out):.4f}:d={min(fade_out, dur/2):.4f}:curve={fade_curve}")
            eq_chain.append(f"volume={rel_gain_db:.1f}dB")
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-i", str(norm_seg),
                "-af", ",".join(eq_chain), "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(final_seg),
            ])
            m_bed = measure_loudnorm(final_seg, -16.0, -1.5, 9.0)
            bgm_audit.append({
                "src": Path(bgm["src"]).name,
                "src_start": src_start,
                "out_start": out_start, "out_end": out_end,
                "normalized_base_lufs": base_lufs,
                "vocal_pocket_eq": bool(bgm.get("vocal_pocket_eq", True)),
                "rel_gain_db": rel_gain_db,
                "measured_bed_lufs": float(m_bed["input_i"]),
                "measured_bed_tp": float(m_bed["input_tp"]),
                "delta_below_voice_db": round(-16.0 - float(m_bed["input_i"]), 2),
            })
            inputs.extend(["-i", str(final_seg)])
            chain = [f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"]
            if delay_ms > 0:
                chain.append(f"adelay={delay_ms}|{delay_ms}")
            chain.append(f"apad=whole_dur={total_dur:.6f},atrim=duration={total_dur:.6f}[{lbl}]")
            filter_parts.append(",".join(chain))
        else:
            inputs.extend(["-i", bgm["src"]])
            vol_db = float(bgm.get("volume_db", -22.0))
            chain = [f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo", f"atrim=start={src_start:.4f}:duration={dur:.4f}", "asetpts=PTS-STARTPTS"]
            if fade_in > 0:
                chain.append(f"afade=t=in:st=0:d={min(fade_in, dur/2):.4f}")
            if fade_out > 0:
                chain.append(f"afade=t=out:st={max(0.0, dur - fade_out):.4f}:d={min(fade_out, dur/2):.4f}")
            chain.append(f"volume={vol_db:.1f}dB")
            if delay_ms > 0:
                chain.append(f"adelay={delay_ms}|{delay_ms}")
            chain.append(f"apad=whole_dur={total_dur:.6f},atrim=duration={total_dur:.6f}[{lbl}]")
            filter_parts.append(",".join(chain))
        mix_labels.append(f"[{lbl}]")
        idx += 1

    sfx_audit = []

    def measure_wav_peak_and_active_rms(wav_path: Path) -> tuple[float, float]:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(wav_path), "-ar", "48000", "-ac", "2", "-f", "f32le", "-"],
            capture_output=True, check=True,
        ).stdout
        sig = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)
        pk_db = 20.0 * math.log10(float(np.max(np.abs(sig)) + 1e-12))
        sq = np.mean(sig ** 2, axis=1)
        win = min(len(sq), 4800)  # 100ms active transient window
        if win < len(sq) and win > 0:
            cs = np.cumsum(np.pad(sq, (1, 0)))
            wrms = np.sqrt((cs[win:] - cs[:-win]) / float(win) + 1e-12)
            act_db = 20.0 * math.log10(float(np.max(wrms)))
        else:
            act_db = 20.0 * math.log10(float(np.sqrt(np.mean(sq)) + 1e-12))
        return round(pk_db, 2), round(act_db, 2)

    def ref_bgm_lufs_at(t: float) -> float:
        for b in bgm_audit:
            if b["out_start"] - 0.1 <= t <= b["out_end"] + 0.1:
                return float(b["measured_bed_lufs"])
        if bgm_audit:
            return float(np.mean([b["measured_bed_lufs"] for b in bgm_audit]))
        return -28.0

    for i, sfx in enumerate(cfg.get("sfx_cues", [])):
        out_start = float(sfx["out_start"])
        src_start = float(sfx.get("src_start", 0.0))
        max_dur = float(sfx.get("duration", 2.0))
        fade_out = float(sfx.get("fade_out", 0.08))
        delay_ms = int(round(out_start * 1000))
        lbl = f"sfx{i}"

        if sfx.get("target_active_rms_db") is not None:
            # 科学 SFX 峰值与活跃 100ms RMS 校准：确保每条 SFX 清晰高出 BGM +8~+11 dB，绝不融进 BGM 也不削波！
            raw_sfx = work_dir / f"sfx_seg_{i}_raw.wav"
            cal_sfx = work_dir / f"sfx_seg_{i}_cal.wav"
            pre_c = [f"aresample=48000,aformat=channel_layouts=stereo,atrim=start={src_start:.4f}:duration={max_dur:.4f},asetpts=PTS-STARTPTS"]
            if fade_out > 0:
                pre_c.append(f"afade=t=out:st={max(0.0, max_dur - fade_out):.4f}:d={fade_out:.4f}")
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-i", sfx["src"],
                "-af", ",".join(pre_c), "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(raw_sfx),
            ])
            raw_pk, raw_act = measure_wav_peak_and_active_rms(raw_sfx)
            target_act = float(sfx["target_active_rms_db"])
            pk_ceil = float(sfx.get("peak_ceiling_db", -3.0))
            gain_db = min(target_act - raw_act, pk_ceil - raw_pk)
            run_cmd([
                "ffmpeg", "-y", "-v", "error", "-i", str(raw_sfx),
                "-af", f"volume={gain_db:.2f}dB", "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(cal_sfx),
            ])
            cal_pk, cal_act = measure_wav_peak_and_active_rms(cal_sfx)
            ref_bgm = ref_bgm_lufs_at(out_start)
            sfx_audit.append({
                "idx": i,
                "src": Path(sfx["src"]).name,
                "label": sfx.get("label", f"sfx_{i}"),
                "out_start": out_start,
                "src_start": src_start,
                "duration": max_dur,
                "raw_peak_db": raw_pk,
                "raw_active_rms_db": raw_act,
                "applied_gain_db": round(gain_db, 2),
                "calibrated_peak_db": cal_pk,
                "calibrated_active_rms_db": cal_act,
                "ref_bgm_lufs": ref_bgm,
                "delta_above_bgm_db": round(cal_act - ref_bgm, 2),
            })
            inputs.extend(["-i", str(cal_sfx)])
            chain = [f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"]
            if delay_ms > 0:
                chain.append(f"adelay={delay_ms}|{delay_ms}")
            chain.append(f"apad=whole_dur={total_dur:.6f},atrim=duration={total_dur:.6f}[{lbl}]")
            filter_parts.append(",".join(chain))
        else:
            inputs.extend(["-i", sfx["src"]])
            vol_db = float(sfx.get("volume_db", -12.0))
            chain = [f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo", f"atrim=start={src_start:.4f}:duration={max_dur:.4f}", "asetpts=PTS-STARTPTS"]
            if fade_out > 0:
                chain.append(f"afade=t=out:st={max(0.0, max_dur - fade_out):.4f}:d={fade_out:.4f}")
            chain.append(f"volume={vol_db:.1f}dB")
            if delay_ms > 0:
                chain.append(f"adelay={delay_ms}|{delay_ms}")
            chain.append(f"apad=whole_dur={total_dur:.6f},atrim=duration={total_dur:.6f}[{lbl}]")
            filter_parts.append(",".join(chain))
        mix_labels.append(f"[{lbl}]")
        idx += 1

    # 温和透明安全限幅器 (-1.8 dBFS = 0.8128)：守住瞬态不破音不刺耳，随后两遍 loudnorm 精锁 -16 LUFS / <= -1.5 dBTP
    fc = (
        ";".join(filter_parts)
        + f";{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,"
        + "alimiter=limit=0.8128:attack=2:release=40:level=disabled[aout]"
    )
    mixed_raw = work_dir / "mix_raw.wav"
    run_cmd(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", "-acodec", "pcm_s24le", "-ar", "48000", "-ac", "2", str(mixed_raw)])
    mixed_final = work_dir / "mix_final_16lufs.wav"
    ln_info = apply_two_pass_loudnorm(mixed_raw, mixed_final, target_i=-16.0, target_tp=-1.5, target_lra=9.0)
    return mixed_final, {"loudnorm": ln_info, "bgm_audit": bgm_audit, "sfx_audit": sfx_audit, "elapsed_sec": round(time.time() - t0, 2)}



if __name__ == "__main__":
    p = argparse.ArgumentParser(description="人声 + 分段 BGM / 音效，双遍响度处理")
    p.add_argument("config",type=Path)
    p.add_argument("locked",type=Path)
    p.add_argument("directory",type=Path)
    a = p.parse_args()
    cfg = json.loads(a.config.read_text(encoding="utf-8-sig"))
    locked = json.loads((a.locked/"locked.json").read_text(encoding="utf8"))
    a.directory.mkdir(parents=True,exist_ok=False)
    output, audit = build_audio_mix(cfg,a.locked/locked["voice"], locked["frames"]/locked["fps"],a.directory)
    (a.directory/"mix.json").write_text(json.dumps(audit,indent=2),encoding="utf8")
    print(output)
