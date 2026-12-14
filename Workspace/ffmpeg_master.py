#!/usr/bin/env python3
"""Unified FFmpeg 4-bus cinema mix, 2-pass BS.1770 mastering (-14.2 LUFS / -1.0 dBTP), and CRF 16-17 faststart muxer."""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import warnings
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
VOCAL_CHAIN = (
    "highpass=f=80,"
    "equalizer=f=160:t=q:w=1.2:g=2,"
    "equalizer=f=3500:t=q:w=1.2:g=3,"
    "equalizer=f=10000:t=q:w=1.2:g=1.5,"
    "volume=6dB,"
    "acompressor=threshold=-18dB:ratio=3:attack=5:release=60,"
    "alimiter=limit=0.89"
)


def _env() -> dict:
    env = os.environ.copy()
    env.setdefault("TEMP", "E:/doordie/remotion-tmp")
    env.setdefault("TMP", "E:/doordie/remotion-tmp")
    return env


def run_ffmpeg(args: list[str]) -> subprocess.CompletedProcess:
    res = subprocess.run(["ffmpeg", "-y", "-hide_banner"] + args, env=_env(), capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{' '.join(args)}\n{res.stderr}")
    return res


def load_stereo_48k(path: Path, total_samples: int | None = None) -> np.ndarray:
    x, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0)
    if total_samples is not None:
        out = np.zeros((total_samples, 2), dtype=np.float64)
        n = min(len(x), total_samples)
        out[:n] = x[:n]
        return out
    return x


def process_vo(in_audio: Path, out_wav: Path) -> Path:
    """Apply Bus 1 broadcast vocal EQ, +6dB pre-trim, 3:1 compression, and limiter -> 48kHz PCM24 WAV."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    run_ffmpeg(["-loglevel", "error", "-i", str(in_audio), "-af", VOCAL_CHAIN, "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s24le", str(out_wav)])
    return out_wav


def mix_four_buses(
    vo_wav: Path,
    amb_wav: Path | None,
    sfx_wav: Path | None,
    tension_wav: Path | None,
    out_premix: Path,
    duration_s: float = 30.0,
    interior_windows: list[tuple[float, float]] | None = None,
    stop_downs: list[tuple[float, float]] | None = None,
) -> Path:
    """Combine Bus 1 VO, Bus 2 (~900Hz interior-muffled) Ambience, Bus 3 Foley/SFX, and Bus 4 Tension + 0.35s stop_downs."""
    n_samples = int(round(duration_s * SR))
    t_axis = np.arange(n_samples) / SR

    vo = load_stereo_48k(vo_wav, n_samples)
    v_abs = np.mean(np.abs(vo), axis=1)
    win = int(0.060 * SR)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 1.0 - 0.50 * np.clip(v_env / 0.06, 0.0, 1.0)

    # 0.35 s (default) stop_down silence pockets before reveals/twists
    stop_env = np.ones(n_samples, dtype=np.float64)
    for t_start, dur in (stop_downs or []):
        t_end = t_start + dur
        fd = 0.045
        pocket = np.minimum(np.clip((t_axis - t_start) / fd, 0.0, 1.0), np.clip((t_end - t_axis) / fd, 0.0, 1.0))
        stop_env *= 1.0 - 0.88 * pocket

    # Bus 2: Ambient stereo bed with ~900 Hz low-pass muffle during sealed interior spans
    amb_bus = np.zeros((n_samples, 2), dtype=np.float64)
    if amb_wav and amb_wav.exists():
        amb_bright = load_stereo_48k(amb_wav, n_samples)
        if interior_windows:
            b_lp, a_lp = signal.butter(4, 900.0 / (0.5 * SR), btype="lowpass")
            amb_muffled = signal.filtfilt(b_lp, a_lp, amb_bright, axis=0) * 0.65
            m_env = np.zeros(n_samples, dtype=np.float64)
            for t0, t1 in interior_windows:
                m_win = np.minimum(np.clip((t_axis - t0) / 0.12, 0.0, 1.0), np.clip((t1 - t_axis) / 0.12, 0.0, 1.0))
                m_env = np.maximum(m_env, m_win)
            amb_bus = amb_bright * (1.0 - m_env)[:, None] + amb_muffled * m_env[:, None]
        else:
            amb_bus = amb_bright
        amb_bus *= (stop_env * duck)[:, None]

    # Bus 3: Dense earshot SFX / foley bus
    sfx_bus = load_stereo_48k(sfx_wav, n_samples) if (sfx_wav and sfx_wav.exists()) else np.zeros((n_samples, 2), dtype=np.float64)

    # Bus 4: Tension pulse ducked & gated by stop_downs
    ten_bus = np.zeros((n_samples, 2), dtype=np.float64)
    if tension_wav and tension_wav.exists():
        ten_bus = load_stereo_48k(tension_wav, n_samples) * (stop_env * duck)[:, None]

    premix = vo + amb_bus + sfx_bus + ten_bus
    out_premix.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out_premix), premix.astype(np.float32), SR, subtype="PCM_24")
    return out_premix


def _parse_ebur_float(raw: str) -> float | None:
    val = raw.strip().lower()
    if val in ("-inf", "-infinity"):
        return float("-inf")
    if val in ("+inf", "inf", "infinity"):
        return float("inf")
    try:
        return float(val)
    except ValueError:
        return None


def master_two_pass(
    in_wav: Path,
    out_wav: Path,
    target_i: float = -14.2,
    target_tp: float = -1.3,
    target_lra: float = 7.0,
    strict_linear: bool = False,
) -> dict:
    """Two-pass BS.1770 / EBU R128 loudnorm master.

    target_tp (-1.3 to -1.6 dBTP; build_audio uses -1.6/-2.0/-2.4 retry ladder) is the
    pre-AAC WAV ceiling so that final AAC encoding in MP4 exports stays at or below -1.0 dBTP.
    """
    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(in_wav)],
            env=_env(),
            text=True,
        ).strip()
    )
    fade_st = max(0.05, dur - 0.060)
    pre_af = f"highpass=f=28,afade=t=in:st=0:d=0.003,afade=t=out:st={fade_st:.3f}:d=0.060"

    p1 = run_ffmpeg(
        [
            "-i",
            str(in_wav),
            "-af",
            f"{pre_af},loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            os.devnull,
        ]
    )
    m1 = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, flags=re.S)
    if not m1:
        raise RuntimeError("Failed to parse pass 1 loudnorm JSON")
    st = json.loads(m1.group(0))

    af2 = (
        f"{pre_af},loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:linear=true:"
        f"measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
        f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:"
        f"offset={st['target_offset']}:print_format=json"
    )
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    p2 = run_ffmpeg(["-i", str(in_wav), "-af", af2, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(out_wav)])
    m2 = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", p2.stderr, flags=re.S)
    if not m2:
        raise RuntimeError("Failed to parse pass 2 loudnorm JSON")
    out = json.loads(m2.group(0))
    if out.get("normalization_type") == "dynamic":
        msg = (
            f"loudnorm fell back to dynamic normalization (input_i={out.get('input_i')}, "
            f"input_tp={out.get('input_tp')}, target_tp={target_tp})"
        )
        if strict_linear:
            raise RuntimeError(msg)
        warnings.warn(msg, RuntimeWarning, stacklevel=2)
    return out


def parse_ebur128_output(stderr_text: str, file_label: str = "") -> dict:
    """Parse ffmpeg ebur128 stderr output including -inf/+inf edge values."""
    m_i = re.search(r"Integrated loudness:\s+I:\s+([+-]?(?:[\d.]+|inf))\s+LUFS", stderr_text, flags=re.IGNORECASE)
    m_tp = re.search(r"True peak:\s+Peak:\s+([+-]?(?:[\d.]+|inf))\s+dBFS", stderr_text, flags=re.IGNORECASE)
    m_lra = re.search(r"Loudness range:\s+LRA:\s+([+-]?(?:[\d.]+|inf))\s+LU", stderr_text, flags=re.IGNORECASE)
    return {
        "file": file_label,
        "integrated_lufs": _parse_ebur_float(m_i.group(1)) if m_i else None,
        "true_peak_dbtp": _parse_ebur_float(m_tp.group(1)) if m_tp else None,
        "lra_lu": _parse_ebur_float(m_lra.group(1)) if m_lra else None,
    }


def measure_media(path: Path) -> dict:
    eb = run_ffmpeg(["-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true", "-f", "null", os.devnull])
    return parse_ebur128_output(eb.stderr, file_label=str(path))


def assert_broadcast_master(metrics: dict) -> tuple[bool, str]:
    """Check integrated loudness within -14.2 +/- 0.3 LUFS and true peak <= -1.0 dBTP."""
    lufs = metrics.get("integrated_lufs")
    tp = metrics.get("true_peak_dbtp")
    if lufs is None or tp is None or not math.isfinite(lufs) or not math.isfinite(tp):
        return False, f"Invalid non-finite loudness metrics: I={lufs}, TP={tp}"
    if abs(lufs + 14.2) > 0.3:
        return False, f"Integrated loudness {lufs} LUFS outside -14.2 +/- 0.3 LUFS"
    if tp > -1.0:
        return False, f"True peak {tp} dBTP exceeds -1.0 dBTP ceiling"
    return True, "OK"


def mux_faststart(video_mp4: Path, audio_wav: Path, out_mp4: Path, crf: int = 17, stream_copy_video: bool = False) -> dict:
    """Mux H.264 CRF 16-17 + AAC 192k 48kHz with +faststart and measure final MP4 loudness."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    vcodec = ["-c:v", "copy"] if stream_copy_video else ["-c:v", "libx264", "-crf", str(crf), "-preset", "medium", "-pix_fmt", "yuv420p"]
    run_ffmpeg([
        "-i", str(video_mp4), "-i", str(audio_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        *vcodec, "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
        "-movflags", "+faststart", "-shortest", str(out_mp4),
    ])
    return measure_media(out_mp4)


def main():
    ap = argparse.ArgumentParser(description="E:\\doordie FFmpeg 4-bus broadcast mix, loudnorm master, and CRF mux utility.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_vo = sub.add_parser("vo", help="Process Bus 1 broadcast VO WAV")
    p_vo.add_argument("input", type=Path)
    p_vo.add_argument("output", type=Path)

    p_m = sub.add_parser("master", help="2-pass BS.1770 master (-14.2 LUFS / -1.0 dBTP target)")
    p_m.add_argument("input", type=Path)
    p_m.add_argument("output", type=Path)
    p_m.add_argument("--lufs", type=float, default=-14.2)
    p_m.add_argument("--tp", type=float, default=-1.3)

    p_x = sub.add_parser("mux", help="Mux video + mastered audio into CRF 16-17 faststart MP4")
    p_x.add_argument("video", type=Path)
    p_x.add_argument("audio", type=Path)
    p_x.add_argument("output", type=Path)
    p_x.add_argument("--crf", type=int, default=17)
    p_x.add_argument("--copy-video", action="store_true")

    p_v = sub.add_parser("verify", help="Measure LUFS & true peak via ebur128")
    p_v.add_argument("input", type=Path)
    p_v.add_argument(
        "--assert",
        dest="assert_ok",
        action="store_true",
        help="Exit non-zero unless -14.2+/-0.3 LUFS and TP<=-1.0 dBTP",
    )

    args = ap.parse_args()
    if args.cmd == "vo":
        process_vo(args.input, args.output)
        print(json.dumps(measure_media(args.output), indent=2))
    elif args.cmd == "master":
        rep = master_two_pass(args.input, args.output, target_i=args.lufs, target_tp=args.tp)
        rep.update(measure_media(args.output))
        print(json.dumps(rep, indent=2))
    elif args.cmd == "mux":
        print(json.dumps(mux_faststart(args.video, args.audio, args.output, crf=args.crf, stream_copy_video=args.copy_video), indent=2))
    elif args.cmd == "verify":
        metrics = measure_media(args.input)
        print(json.dumps(metrics, indent=2))
        if args.assert_ok:
            ok, reason = assert_broadcast_master(metrics)
            if not ok:
                print(f"[ASSERT FAILED] {reason}", file=sys.stderr)
                sys.exit(1)


if __name__ == "__main__":
    main()
