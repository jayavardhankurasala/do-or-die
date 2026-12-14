import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
DUR_S = 30.0
N_SAMPLES = int(DUR_S * SR)

ROOT = Path(r"E:\doordie\Workspace\test_short_02")
VOICE_WAV = ROOT / "voice" / "voice.wav"
AUDIO_DIR = ROOT / "audio"
RAW_DIR = AUDIO_DIR / "raw"
SHARED_RAW = Path(r"E:\doordie\Workspace\test_short_01\audio\raw")

ENV = os.environ.copy()
ENV["EARSHOT_THREADS"] = "3"
ENV["TEMP"] = "E:/doordie/remotion-tmp"
ENV["TMP"] = "E:/doordie/remotion-tmp"


def ensure_raw_from_shared_or_earshot(name: str, cmd_args: list[str]) -> Path:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dst = RAW_DIR / f"{name}.wav"
    if dst.exists() and dst.stat().st_size > 1000:
        return dst
    shared = SHARED_RAW / f"{name}.wav"
    if shared.exists() and shared.stat().st_size > 1000:
        shutil.copy2(shared, dst)
        return dst
    cmd = ["earshot", "--threads", "3"] + cmd_args + ["-o", str(dst)]
    res = subprocess.run(cmd, env=ENV, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"earshot failed: {' '.join(cmd)}\n{res.stderr}")
    return dst


def load_stereo_48k(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0)
    return x


def db2amp(db: float) -> float:
    return 10.0 ** (db / 20.0)


def detect_peak_s(x: np.ndarray) -> float:
    idx = int(np.argmax(np.max(np.abs(x), axis=1)))
    return idx / SR


def fade_edges(x: np.ndarray, in_s: float = 0.004, out_s: float = 0.018) -> np.ndarray:
    y = x.copy()
    ni = min(len(y), int(in_s * SR))
    if ni > 1:
        t = np.linspace(0.0, np.pi, ni)
        y[:ni] *= (0.5 * (1.0 - np.cos(t)))[:, None]
    no = min(len(y), int(out_s * SR))
    if no > 1:
        t = np.linspace(0.0, np.pi, no)
        y[-no:] *= (0.5 * (1.0 + np.cos(t)))[:, None]
    return y


def loop_fill(x: np.ndarray, total_samples: int, xfade_s: float = 1.0) -> np.ndarray:
    xf = min(len(x) // 4, int(xfade_s * SR))
    step = len(x) - xf
    out = np.zeros((total_samples, 2), dtype=np.float64)
    pos = 0
    while pos < total_samples:
        chunk = x.copy()
        if pos > 0 and xf > 1:
            t = np.linspace(0.0, np.pi, xf)
            chunk[:xf] *= (0.5 * (1.0 - np.cos(t)))[:, None]
        if pos + len(chunk) < total_samples and xf > 1:
            t = np.linspace(0.0, np.pi, xf)
            chunk[-xf:] *= (0.5 * (1.0 + np.cos(t)))[:, None]
        end = min(total_samples, pos + len(chunk))
        out[pos:end] += chunk[: end - pos]
        pos += step
    return out


def add_at(bus: np.ndarray, clip: np.ndarray, t_start_s: float, gain_db: float = 0.0):
    s0 = int(round(t_start_s * SR))
    clip = fade_edges(clip, 0.003, 0.018) * db2amp(gain_db)
    if s0 < 0:
        clip = clip[-s0:]
        s0 = 0
    if s0 >= len(bus) or len(clip) == 0:
        return
    n = min(len(clip), len(bus) - s0)
    bus[s0 : s0 + n] += clip[:n]


def ffmpeg_two_pass_master(in_wav: Path, out_wav: Path, target_i: float = -14.2, target_tp: float = -1.3, target_lra: float = 7.0) -> dict:
    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-i", str(in_wav),
            "-af", f"highpass=f=28,afade=t=in:st=0:d=0.003,afade=t=out:st={DUR_S - 0.060:.3f}:d=0.060,"
                   f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f", "null", os.devnull,
        ],
        env=ENV, capture_output=True, text=True,
    )
    if p1.returncode != 0:
        raise RuntimeError(p1.stderr)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, flags=re.S)
    stats = json.loads(m.group(0))

    af2 = (
        f"highpass=f=28,afade=t=in:st=0:d=0.003,afade=t=out:st={DUR_S - 0.060:.3f}:d=0.060,"
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:print_format=json"
    )
    p2 = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-i", str(in_wav),
            "-af", af2, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(out_wav),
        ],
        env=ENV, capture_output=True, text=True,
    )
    if p2.returncode != 0:
        raise RuntimeError(p2.stderr)
    m2 = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", p2.stderr, flags=re.S)
    return json.loads(m2.group(0)) if m2 else {}


def main():
    # Ambience beds
    gale_wav = ensure_raw_from_shared_or_earshot("bed_gale", ["make", "--sound", "wind/gale", "--dur", "20.000"])
    rain_wav = ensure_raw_from_shared_or_earshot("bed_rain", ["make", "--sound", "rain/tin_roof", "--dur", "20.000"])
    drone_wav = ensure_raw_from_shared_or_earshot("bed_drone", ["make", "--sound", "drone/dark", "--dur", "5.000"])

    # Peak-aligned SFX cues mapped strictly to test_short_02 beats
    cue_specs = [
        ("pro_pop_in/knock", "sfx_cat5_pop", ["sfx", "render", "pro_pop_in/knock", "--sr", "48000"], 0.81, -7.5),
        ("whoosh_fast/whip", "sfx_whip1", ["sfx", "render", "whoosh_fast/whip", "--dur", "0.360", "--apex", "0.140", "--sr", "48000"], 5.36, -4.5),
        ("ui_pop/soft", "sfx_xray1_pop", ["sfx", "render", "ui_pop/soft", "--sr", "48000"], 7.98, -8.5),
        ("pro_pop_in/airy", "sfx_pip_pop", ["sfx", "render", "pro_pop_in/airy", "--sr", "48000"], 9.48, -7.0),
        ("pro_impact/deep", "sfx_flip_deep", ["sfx", "render", "pro_impact/deep", "--sr", "48000"], 10.55, -2.5),
        ("cut_hit/punch", "sfx_flip_punch", ["sfx", "render", "cut_hit/punch", "--sr", "48000"], 10.55, -5.0),
        ("whoosh_fast/reverse", "sfx_rew_whip", ["sfx", "render", "whoosh_fast/reverse", "--dur", "0.360", "--apex", "0.220", "--sr", "48000"], 12.16, -5.0),
        ("cut_hit/sub", "sfx_anchor_sub", ["sfx", "render", "cut_hit/sub", "--sr", "48000"], 12.43, -5.0),
        ("metal/drop", "foley_metal_drop", ["make", "--sound", "metal/drop", "--no-loop"], 13.00, -10.0),
        ("cut_hit/air", "sfx_bury_air", ["sfx", "render", "cut_hit/air", "--sr", "48000"], 14.68, -7.5),
        ("pro_pop/boop", "sfx_anchor_pop", ["sfx", "render", "pro_pop/boop", "--sr", "48000"], 15.81, -7.5),
        ("pro_whoosh_big/windy", "sfx_wind_anchor", ["sfx", "render", "pro_whoosh_big/windy", "--dur", "0.650", "--apex", "0.250", "--sr", "48000"], 15.86, -8.5),
        ("splash/big", "foley_splash_big", ["make", "--sound", "splash/big", "--no-loop"], 17.55, -7.5),
        ("drip/bloop", "sfx_flood_bloop", ["sfx", "render", "drip/bloop", "--sr", "48000"], 18.00, -8.0),
        ("lock/latch", "foley_latch", ["make", "--sound", "lock/latch", "--no-loop"], 19.28, -6.5),
        ("ui_pop/step", "sfx_hatch_pop", ["sfx", "render", "ui_pop/step", "--sr", "48000"], 19.28, -8.0),
        ("pro_pop_in/round", "sfx_snorkel_pop", ["sfx", "render", "pro_pop_in/round", "--sr", "48000"], 20.83, -7.5),
        ("pro_pop/bloop", "sfx_xray2_pop", ["sfx", "render", "pro_pop/bloop", "--sr", "48000"], 21.92, -8.5),
        ("pro_whoosh_big/swell", "sfx_xray2_swell", ["sfx", "render", "pro_whoosh_big/swell", "--dur", "0.720", "--apex", "0.300", "--sr", "48000"], 21.95, -9.0),
        ("note/wind_chime", "foley_chime", ["make", "--sound", "note/wind_chime", "--no-loop"], 25.85, -13.0),
        ("pro_riser/air_gate", "sfx_drop_riser", ["sfx", "render", "pro_riser/air_gate", "--dur", "0.650", "--sr", "48000"], 27.98, -7.5),
        ("impact/metal", "sfx_stack_metal", ["sfx", "render", "impact/metal", "--dur", "1.800", "--sr", "48000"], 28.00, -2.0),
        ("impact/punch", "sfx_stack_punch", ["sfx", "render", "impact/punch", "--dur", "1.400", "--sr", "48000"], 28.00, -3.0),
    ]

    sfx_bus = np.zeros((N_SAMPLES, 2), dtype=np.float64)
    cue_log = []
    for cid, name, args, t_cue, gain_db in cue_specs:
        wpath = ensure_raw_from_shared_or_earshot(name, args)
        clip = load_stereo_48k(wpath)
        peak_s = detect_peak_s(clip)
        t_start = t_cue - peak_s
        add_at(sfx_bus, clip, t_start, gain_db=gain_db)
        cue_log.append({"id": cid, "name": name, "t_cue_s": t_cue, "peak_s": round(peak_s, 4), "t_start_s": round(t_start, 4), "gain_db": gain_db})

    gale = loop_fill(load_stereo_48k(gale_wav), N_SAMPLES, 1.0) * db2amp(-17.5)
    rain = loop_fill(load_stereo_48k(rain_wav), N_SAMPLES, 1.0) * db2amp(-19.5)
    drone = loop_fill(load_stereo_48k(drone_wav), N_SAMPLES, 0.8) * db2amp(-22.0)

    t_axis = np.arange(N_SAMPLES) / SR
    storm_env = 1.0 - np.clip((t_axis - 25.70) / 0.75, 0.0, 1.0)
    drone_in = np.clip((t_axis - 5.10) / 0.35, 0.0, 1.0)
    drone_out = 1.0 - np.clip((t_axis - 25.55) / 0.45, 0.0, 1.0)
    bed_bus = (gale + rain) * storm_env[:, None] + drone * (drone_in * drone_out)[:, None]

    # Stop-down pockets before flip (10.18..10.53s) and stacked drop slam (27.25..27.70s)
    stop_env = np.ones(N_SAMPLES, dtype=np.float64)
    for t_a, t_b in [(10.18, 10.53), (27.25, 27.70)]:
        fade_d = 0.045
        pocket = np.minimum(np.clip((t_axis - t_a) / fade_d, 0.0, 1.0), np.clip((t_b - t_axis) / fade_d, 0.0, 1.0))
        stop_env *= 1.0 - 0.88 * pocket

    voice_raw = load_stereo_48k(VOICE_WAV)
    voice_bus = np.zeros((N_SAMPLES, 2), dtype=np.float64)
    nv = min(len(voice_raw), N_SAMPLES)
    voice_bus[:nv] = voice_raw[:nv]
    b_hp, a_hp = signal.butter(2, 55.0 / (0.5 * SR), btype="highpass")
    voice_bus = signal.filtfilt(b_hp, a_hp, voice_bus, axis=0)

    v_abs = np.mean(np.abs(voice_bus), axis=1)
    win = int(0.060 * SR)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck_factor = 1.0 - 0.50 * np.clip(v_env / 0.06, 0.0, 1.0)
    bed_bus = fade_edges(bed_bus * (stop_env * duck_factor)[:, None], 0.08, 0.25)

    voice_bus *= db2amp(+2.0)
    premix = voice_bus + bed_bus + sfx_bus
    premix_wav = AUDIO_DIR / "premix.wav"
    master_wav = AUDIO_DIR / "mix_master.wav"
    master_rep = AUDIO_DIR / "master_report.json"

    sf.write(str(premix_wav), premix.astype(np.float32), SR, subtype="PCM_24")
    (AUDIO_DIR / "cues_placed.json").write_text(json.dumps(cue_log, indent=2), encoding="utf-8")

    stats = ffmpeg_two_pass_master(premix_wav, master_wav, target_i=-14.2, target_tp=-2.2, target_lra=7.0)
    master_rep.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"Placed {len(cue_log)} peak-aligned SFX cues -> {master_wav}")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
