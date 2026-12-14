import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

SR = 48000
DUR_S = 30.0
N_SAMPLES = int(DUR_S * SR)

ROOT = Path(r"E:\doordie\Workspace\test_short_01")
VOICE_WAV = ROOT / "voice" / "voice.wav"
AUDIO_DIR = ROOT / "audio"
RAW_DIR = AUDIO_DIR / "raw"
MASTER_SCRIPT = Path(r"E:\doordie\.agents\skills\real-sound\scripts\master.py")

ENV = os.environ.copy()
ENV["EARSHOT_THREADS"] = "3"
ENV["TEMP"] = "E:/doordie/remotion-tmp"
ENV["TMP"] = "E:/doordie/remotion-tmp"


def run_cmd(cmd):
    res = subprocess.run(cmd, env=ENV, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res.stdout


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


def fade_edges(x: np.ndarray, in_s: float = 0.004, out_s: float = 0.015) -> np.ndarray:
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


def render_sfx(sound_id: str, out_name: str, dur: float | None = None, apex: float | None = None) -> tuple[Path, float]:
    out_wav = RAW_DIR / f"{out_name}.wav"
    cmd = ["earshot", "--threads", "3", "sfx", "render", sound_id, "-o", str(out_wav), "--sr", "48000", "--json"]
    if dur is not None:
        cmd.extend(["--dur", f"{dur:.3f}"])
    if apex is not None:
        cmd.extend(["--apex", f"{apex:.3f}"])
    stdout = run_cmd(cmd)
    data = json.loads(stdout[stdout.find("{") :])
    peak_s = float(data.get("peak_s", 0.0))
    return out_wav, peak_s


def make_sound(sound_id: str, out_name: str, dur: float | None = None, no_loop: bool = True) -> Path:
    out_wav = RAW_DIR / f"{out_name}.wav"
    cmd = ["earshot", "--threads", "3", "make", "--sound", sound_id, "-o", str(out_wav), "--json"]
    if dur is not None:
        cmd.extend(["--dur", f"{dur:.3f}"])
    if no_loop:
        cmd.append("--no-loop")
    run_cmd(cmd)
    return out_wav


def detect_peak_s(x: np.ndarray) -> float:
    idx = int(np.argmax(np.max(np.abs(x), axis=1)))
    return idx / SR


def add_at(bus: np.ndarray, clip: np.ndarray, t_start_s: float, gain_db: float = 0.0):
    s0 = int(round(t_start_s * SR))
    g = db2amp(gain_db)
    clip = fade_edges(clip, 0.003, 0.018) * g
    if s0 < 0:
        clip = clip[-s0:]
        s0 = 0
    if s0 >= len(bus) or len(clip) == 0:
        return
    n = min(len(clip), len(bus) - s0)
    bus[s0 : s0 + n] += clip[:n]


def ffmpeg_two_pass_master(in_wav: Path, out_wav: Path, target_i: float = -14.2, target_tp: float = -1.0, target_lra: float = 7.0) -> dict:
    # Apply 28 Hz high-pass, 3ms head fade-in and 60ms tail fade-out before two-pass BS.1770 loudnorm
    # Pass 1: measure loudnorm stats
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-i",
            str(in_wav),
            "-af",
            f"highpass=f=28,afade=t=in:st=0:d=0.003,afade=t=out:st={DUR_S - 0.060:.3f}:d=0.060,"
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json",
            "-f",
            "null",
            os.devnull,
        ],
        env=ENV,
        capture_output=True,
        text=True,
    )
    if p1.returncode != 0:
        raise RuntimeError(f"loudnorm pass 1 failed:\n{p1.stderr}")
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, flags=re.S)
    if not m:
        raise RuntimeError(f"Failed to parse loudnorm pass 1 JSON from:\n{p1.stderr[-800:]}")
    stats = json.loads(m.group(0))

    # Pass 2: linear mode to hit exact target LUFS and TP
    af2 = (
        f"highpass=f=28,afade=t=in:st=0:d=0.003,afade=t=out:st={DUR_S - 0.060:.3f}:d=0.060,"
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:linear=true:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:print_format=json"
    )
    p2 = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-i",
            str(in_wav),
            "-af",
            af2,
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-c:a",
            "pcm_s24le",
            str(out_wav),
        ],
        env=ENV,
        capture_output=True,
        text=True,
    )
    if p2.returncode != 0:
        raise RuntimeError(f"loudnorm pass 2 failed:\n{p2.stderr}")
    m2 = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", p2.stderr, flags=re.S)
    out_stats = json.loads(m2.group(0)) if m2 else {}
    return out_stats


def build_premix(premix_wav: Path):
    # 1. Generate ambient/foley beds via earshot make
    gale_wav = make_sound("wind/gale", "bed_gale", dur=20.0, no_loop=False)
    rain_wav = make_sound("rain/tin_roof", "bed_rain", dur=20.0, no_loop=False)
    drone_wav = make_sound("drone/dark", "bed_drone", dur=5.0, no_loop=False)
    metal_drop_wav = make_sound("metal/drop", "foley_metal_drop", no_loop=True)
    splash_wav = make_sound("splash/big", "foley_splash_big", no_loop=True)
    latch_wav = make_sound("lock/latch", "foley_latch", no_loop=True)
    chime_wav = make_sound("note/wind_chime", "foley_chime", no_loop=True)

    # 2. Render beat-locked bank SFX via earshot sfx render (48kHz, measured peak_s)
    sfx_specs = [
        ("pro_pop_in/knock", "sfx_cat5_pop", None, None, 0.81, -7.5),
        ("whoosh_fast/whip", "sfx_whip1", 0.36, 0.14, 5.41, -4.5),
        ("ui_pop/soft", "sfx_xray1_pop", None, None, 8.28, -8.5),
        ("pro_pop_in/airy", "sfx_pip_pop", None, None, 9.93, -7.0),
        ("pro_impact/deep", "sfx_flip_deep", None, None, 10.95, -2.5),
        ("cut_hit/punch", "sfx_flip_punch", None, None, 10.95, -5.0),
        ("whoosh_fast/reverse", "sfx_rew_whip", 0.36, 0.22, 12.56, -5.0),
        ("cut_hit/sub", "sfx_anchor_sub", None, None, 12.88, -5.0),
        ("cut_hit/air", "sfx_bury_air", None, None, 15.08, -7.5),
        ("pro_pop/boop", "sfx_anchor_pop", None, None, 16.18, -7.5),
        ("pro_whoosh_big/windy", "sfx_wind_anchor", 0.65, 0.25, 16.24, -8.5),
        ("drip/bloop", "sfx_flood_bloop", None, None, 18.35, -8.0),
        ("ui_pop/step", "sfx_hatch_pop", None, None, 19.68, -8.0),
        ("pro_pop_in/round", "sfx_snorkel_pop", None, None, 21.21, -7.5),
        ("pro_whoosh_big/swell", "sfx_xray2_swell", 0.72, 0.30, 22.48, -9.5),
        ("pro_pop/bloop", "sfx_xray2_pop", None, None, 22.45, -8.5),
        ("pro_riser/air_gate", "sfx_drop_riser", 0.65, None, 28.34, -8.0),
        ("impact/metal", "sfx_stack_metal", 1.80, None, 28.38, -2.5),
        ("impact/punch", "sfx_stack_punch", 1.40, None, 28.38, -3.5),
    ]

    cue_log = []
    sfx_bus = np.zeros((N_SAMPLES, 2), dtype=np.float64)

    for sid, name, dur, apex, t_cue, gain_db in sfx_specs:
        wav_path, peak_s = render_sfx(sid, name, dur=dur, apex=apex)
        clip = load_stereo_48k(wav_path)
        t_start = t_cue - peak_s
        add_at(sfx_bus, clip, t_start, gain_db=gain_db)
        cue_log.append(
            {
                "id": sid,
                "name": name,
                "t_cue_s": t_cue,
                "peak_s": round(peak_s, 4),
                "t_start_s": round(t_start, 4),
                "gain_db": gain_db,
            }
        )

    # Layer foley (metal drop @ piers, big splash @ flood surge, latch @ hatch, chime @ sunny clear)
    foley_items = [
        ("metal/drop", metal_drop_wav, 13.45, -10.5),
        ("splash/big", splash_wav, 18.05, -8.0),
        ("lock/latch", latch_wav, 19.72, -6.5),
        ("note/wind_chime", chime_wav, 26.25, -13.5),
    ]
    for fid, fpath, t_cue, gain_db in foley_items:
        clip = load_stereo_48k(fpath)
        p_s = detect_peak_s(clip)
        t_start = t_cue - p_s
        add_at(sfx_bus, clip, t_start, gain_db=gain_db)
        cue_log.append(
            {
                "id": fid,
                "name": fpath.stem,
                "t_cue_s": t_cue,
                "peak_s": round(p_s, 4),
                "t_start_s": round(t_start, 4),
                "gain_db": gain_db,
            }
        )

    # 3. Ambience & Tension Bed (storm hurricane gale + rain on tin roof + dark drone)
    gale = loop_fill(load_stereo_48k(gale_wav), N_SAMPLES, 1.0) * db2amp(-17.5)
    rain = loop_fill(load_stereo_48k(rain_wav), N_SAMPLES, 1.0) * db2amp(-19.5)
    drone = loop_fill(load_stereo_48k(drone_wav), N_SAMPLES, 0.8) * db2amp(-22.0)

    t_axis = np.arange(N_SAMPLES) / SR
    # Storm clears smoothly at 26.00 -> 26.65s
    storm_env = 1.0 - np.clip((t_axis - 25.95) / 0.70, 0.0, 1.0)
    # Tension drone enters at Beat 2 (5.20s) and drops out cleanly before sunny twist (26.00s)
    drone_in = np.clip((t_axis - 5.15) / 0.35, 0.0, 1.0)
    drone_out = 1.0 - np.clip((t_axis - 25.80) / 0.45, 0.0, 1.0)
    bed_bus = (gale + rain) * storm_env[:, None] + drone * (drone_in * drone_out)[:, None]

    # Explicit 0.3-0.5s stop-downs before major reveals:
    # 1) 10.55 -> 10.92s (0.37s drop before container flip slam)
    # 2) 27.60 -> 28.05s (0.45s stop-down right before stacked container drop @ 28.35s)
    stop_env = np.ones(N_SAMPLES, dtype=np.float64)
    for t_a, t_b in [(10.55, 10.92), (27.60, 28.05)]:
        fade_d = 0.045
        m_down = np.clip((t_axis - t_a) / fade_d, 0.0, 1.0)
        m_up = np.clip((t_b - t_axis) / fade_d, 0.0, 1.0)
        pocket = np.minimum(m_down, m_up)
        stop_env *= 1.0 - 0.88 * pocket  # -18.4 dB deep pocket

    # 4. Voice bus + speech-driven gentle bed ducking (-6 dB under speech)
    voice_raw = load_stereo_48k(VOICE_WAV)
    voice_bus = np.zeros((N_SAMPLES, 2), dtype=np.float64)
    nv = min(len(voice_raw), N_SAMPLES)
    voice_bus[:nv] = voice_raw[:nv]
    # 28 Hz HPF + tiny 3.2 kHz clarity shelf via biquad
    b_hp, a_hp = signal.butter(2, 55.0 / (0.5 * SR), btype="highpass")
    voice_bus = signal.filtfilt(b_hp, a_hp, voice_bus, axis=0)
    # Smooth RMS envelope for voice-aware ducking on bed
    v_abs = np.mean(np.abs(voice_bus), axis=1)
    win = int(0.060 * SR)
    kernel = np.ones(win) / win
    v_env = np.convolve(v_abs, kernel, mode="same")
    duck_factor = 1.0 - 0.50 * np.clip(v_env / 0.06, 0.0, 1.0)  # up to -6 dB duck

    bed_bus *= (stop_env * duck_factor)[:, None]
    # Gentle head fade-in and tail fade-out
    bed_bus = fade_edges(bed_bus, 0.08, 0.25)

    # Voice gain scaled cleanly above bed + SFX
    voice_bus *= db2amp(+2.0)

    premix = voice_bus + bed_bus + sfx_bus
    sf.write(str(premix_wav), premix.astype(np.float32), SR, subtype="PCM_24")
    (AUDIO_DIR / "cues_placed.json").write_text(json.dumps(cue_log, indent=2), encoding="utf-8")
    print(f"Placed {len(cue_log)} peak-aligned SFX cues -> {premix_wav}")


def main():
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    master_only = "--master-only" in sys.argv
    premix_wav = AUDIO_DIR / "premix.wav"
    master_wav = AUDIO_DIR / "mix_master.wav"
    master_rep = AUDIO_DIR / "master_report.json"

    if not (master_only and premix_wav.exists()):
        build_premix(premix_wav)

    # 5. Two-pass BS.1770 / EBU R128 master to -14.2 LUFS / -1.0 dBTP via FFmpeg
    stats = ffmpeg_two_pass_master(premix_wav, master_wav, target_i=-14.2, target_tp=-1.3, target_lra=7.0)
    master_rep.write_text(json.dumps(stats, indent=2), encoding="utf-8")
    print(f"Mastered -> {master_wav}")
    print(master_rep.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
