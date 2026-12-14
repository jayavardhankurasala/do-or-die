#!/usr/bin/env python3
"""Build 4-bus EN cinema mix (audio/mix_en.wav) for venus_bedroom mastered to -14.2 LUFS."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

import ffmpeg_master  # noqa: E402
from lib.audio_utils import (  # noqa: E402
    SR,
    add_at,
    assert_broadcast_master,
    db2amp,
    fade_edges,
    loop_fill,
)
from lib.paths import configure_temp_env  # noqa: E402

ROOT = WORKSPACE_DIR / "venus_bedroom"
VOICE_DIR = ROOT / "voice"
AUDIO_DIR = ROOT / "audio"
RAW_DIR = AUDIO_DIR / "raw"
FPS = 30.0
VISUAL_LEAD_S = 1.0 / FPS  # Visuals lead SFX peaks by 1 frame (0-2 f rule)

configure_temp_env()


def load_raw_clip(name: str, manifest: dict) -> tuple[np.ndarray, float]:
    path = RAW_DIR / f"{name}.wav"
    clip = ffmpeg_master.load_stereo_48k(path)
    peak_s = float(manifest[name]["peak_s"]) if name in manifest else float(np.argmax(np.max(np.abs(clip), axis=1)) / SR)
    return clip, peak_s


def window_env(t_axis: np.ndarray, windows: list[tuple[float, float]], fade_s: float = 0.22) -> np.ndarray:
    env = np.zeros(len(t_axis), dtype=np.float64)
    for t0, t1 in windows:
        w = np.minimum(np.clip((t_axis - t0) / fade_s, 0.0, 1.0), np.clip((t1 - t_axis) / fade_s, 0.0, 1.0))
        env = np.maximum(env, w)
    return env


def build_ambience_bus(lang_ts: dict, dur_s: float, manifest: dict) -> np.ndarray:
    n_samples = int(round(dur_s * SR))
    t_axis = np.arange(n_samples) / SR
    shots = {int(s["shot"]): s for s in lang_ts["shots"]}

    fire, _ = load_raw_clip("bed_venus_fire", manifest)
    wind, _ = load_raw_clip("bed_venus_wind", manifest)
    quake, _ = load_raw_clip("bed_venus_quake", manifest)
    breeze, _ = load_raw_clip("bed_cloud_breeze", manifest)
    hum, _ = load_raw_clip("bed_cabin_hum", manifest)

    s5_end = float(shots[5]["end_s"])
    s6_start = float(shots[6]["start_s"])

    surf_env = window_env(t_axis, [(0.0, s5_end)], fade_s=0.45)
    cloud_env = window_env(t_axis, [(s6_start - 0.5, dur_s)], fade_s=0.50)

    amb = loop_fill(wind, n_samples, 1.0) * db2amp(-19.5) * surf_env[:, None]
    amb += loop_fill(fire, n_samples, 0.8) * db2amp(-21.5) * surf_env[:, None]
    amb += loop_fill(quake, n_samples, 0.7) * db2amp(-22.5) * surf_env[:, None]

    amb += loop_fill(breeze, n_samples, 1.0) * db2amp(-20.0) * cloud_env[:, None]
    amb += loop_fill(hum, n_samples, 0.8) * db2amp(-24.5) * cloud_env[:, None]
    return fade_edges(amb, 0.05, 0.15)


def build_tension_bus(lang_ts: dict, dur_s: float) -> np.ndarray:
    n_samples = int(round(dur_s * SR))
    t_axis = np.arange(n_samples) / SR
    shots = {int(s["shot"]): s for s in lang_ts["shots"]}
    stop_start, stop_dur = lang_ts["audio_windows"]["stop_downs"][0]

    rate_hz = 1.6 + 1.0 * np.clip(t_axis / max(1.0, float(shots[4]["end_s"])), 0.0, 1.0)
    phase = 2.0 * np.pi * np.cumsum(rate_hz) / SR
    pulse = 0.35 + 0.65 * (0.5 * (1.0 - np.cos(phase))) ** 2
    carrier = 0.78 * np.sin(2.0 * np.pi * 56.0 * t_axis) + 0.22 * np.sin(2.0 * np.pi * 112.0 * t_axis)

    env = np.zeros(n_samples, dtype=np.float64)
    env += 0.35 * window_env(t_axis, [(0.2, float(shots[2]["end_s"]))], fade_s=0.35)
    env += 0.65 * window_env(t_axis, [(float(shots[3]["start_s"]), float(shots[4]["end_s"]))], fade_s=0.35)
    env += 0.45 * window_env(t_axis, [(float(shots[5]["start_s"]), float(shots[5]["end_s"]))], fade_s=0.30)
    env += 0.22 * window_env(t_axis, [(stop_start + stop_dur + 0.1, dur_s - 0.25)], fade_s=0.15)

    sig = carrier * pulse * env * db2amp(-22.0)
    delay = int(0.004 * SR)
    stereo = np.column_stack([sig, np.concatenate([np.zeros(delay), sig[:-delay]])])
    return fade_edges(stereo, 0.06, 0.15)


def build_sfx_bus(lang_ts: dict, words: list[dict], dur_s: float, manifest: dict) -> tuple[np.ndarray, list[dict]]:
    n_samples = int(round(dur_s * SR))
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float64)
    shots = {int(s["shot"]): s for s in lang_ts["shots"]}
    stop_start, stop_dur = lang_ts["audio_windows"]["stop_downs"][0]
    stop_win = (stop_start, stop_start + stop_dur)

    cues_placed: list[dict] = []
    cache: dict[str, tuple[np.ndarray, float]] = {}

    def get_clip(name: str) -> tuple[np.ndarray, float]:
        if name not in cache:
            cache[name] = load_raw_clip(name, manifest)
        return cache[name]

    def place(name: str, t_vis: float, gain_db: float, role: str, lead_s: float = VISUAL_LEAD_S):
        clip, peak_s = get_clip(name)
        t_peak = t_vis + lead_s
        t_start = t_peak - peak_s
        if (stop_start - 0.03) <= t_peak <= (stop_start + stop_dur + 0.01):
            return
        if (stop_start - 0.02) <= t_start <= (stop_start + stop_dur):
            return
        if t_peak < 0.02 or t_peak > dur_s - 0.04:
            return
        add_at(sfx_bus, clip, t_start, gain_db=gain_db, stop_window=stop_win)
        cues_placed.append({
            "role": role,
            "sound": name,
            "t_visual_s": round(t_vis, 4),
            "t_peak_s": round(t_peak, 4),
            "gain_db": gain_db,
        })

    s1, s2, s3, s4, s5, s6, s7 = (shots[i] for i in range(1, 8))

    # Shot 1: Surface cook & bed sheet scorch
    place("foley_shine_match", 0.08, -10.5, "s1_sheet_scorch")
    place("foley_sub_55hz", 0.12, -8.5, "s1_surface_thump")
    place("sfx_impact_rumble", 1.80, -11.5, "s1_heat_surge")

    # Shot 2: Lead pipe droop & molten drips
    t2 = float(s2["start_s"])
    place("sfx_whip_fast", t2, -8.5, "s2_whip_pipe")
    place("sfx_pop_knock", t2 + 0.08, -11.5, "s2_465_badge")
    place("foley_shine_match", t2 + 1.1, -11.5, "s2_lead_heat")
    place("sfx_drip_drop", t2 + 2.3, -9.5, "s2_molten_drop_1")
    place("sfx_drip_bloop", t2 + 3.4, -10.5, "s2_molten_drop_2")
    place("sfx_drip_drop", t2 + 4.3, -10.5, "s2_molten_drop_3")

    # Shot 3: 90x Earth pressure buckle
    t3 = float(s3["start_s"])
    place("sfx_whip_fast", t3, -8.0, "s3_whip_wide")
    place("sfx_glitch_hit", t3 + 0.12, -10.5, "s3_pressure_badge")
    place("foley_sub_55hz", t3 + 0.60, -5.5, "s3_pressure_sub")
    place("sfx_impact_deep", t3 + 0.65, -7.0, "s3_buckle_groan")
    place("foley_break_rock", t3 + 1.85, -9.5, "s3_wall_buckle_crack")

    # Shot 4: Armor plates slam + 02:00 timer + armor cracks
    t4 = float(s4["start_s"])
    t4t = float(s4["timer_s"])
    place("sfx_pop_round", t4, -11.5, "s4_ff_badge")
    place("sfx_metal_crunch", t4 + 0.25, -5.5, "s4_armor_left_slam")
    place("foley_shield_block", t4 + 0.65, -7.5, "s4_armor_roof_slam")
    place("foley_hit_metal", t4 + 1.05, -7.0, "s4_armor_skirt_slam")
    for k in range(4):
        place("sfx_tick_ping", t4t + 0.3 + k * 0.65, -14.5, f"s4_timer_tick_{k}")
    place("foley_break_rock", t4t + 1.8, -7.5, "s4_armor_fracture")
    place("sfx_impact_rumble", t4t + 2.6, -9.5, "s4_venera_limit")

    # Shot 5: Balloon burst + ascent
    t5 = float(s5["start_s"])
    place("foley_latch", t5, -7.5, "s5_hatch_release")
    place("foley_air_inflate", t5 + 0.15, -7.5, "s5_balloon_inflate")
    place("sfx_riser_air", t5 + 0.65, -9.0, "s5_ascent_riser")
    place("sfx_whoosh_swell", t5 + 1.25, -7.0, "s5_launch_whoosh")

    # Shot 6: Calm Golden Cloud Deck + Buoyancy Cutaway
    t6 = float(s6["start_s"])
    t6b = float(s6["balloon_call_s"])
    place("sfx_shimmer_cloud", t6 + 0.15, -13.0, "s6_cloud_emerge")
    place("sfx_pop_airy", t6 + 0.30, -11.5, "s6_55km_badge")
    place("sfx_ui_soft", t6 + 3.2, -14.5, "s6_room_temp_chime")
    place("sfx_pop_knock", t6b, -11.0, "s6_cloud_city_callout")
    place("sfx_ui_step", t6b + 1.4, -14.0, "s6_buoyancy_arrows")

    # Shot 7: Stop-down silence -> Window Open -> Acid Droplets -> Plant Shrivel -> Window Close
    t7s = float(s7["speech_start_s"])
    t7a = float(s7["acid_reveal_s"])
    place("foley_door_slide", t7s + 0.1, -9.5, "s7_window_open")
    place("sfx_drip_bubble", t7s + 1.2, -13.5, "s7_acid_drift_1")
    place("sfx_drip_drop", t7s + 2.0, -13.0, "s7_acid_drift_2")
    place("sfx_glitch_hit", t7a, -10.5, "s7_acid_badge")
    place("foley_shine_match", t7a + 0.15, -8.5, "s7_plant_shrivel_sizzle")
    place("foley_latch", dur_s - 0.65, -9.5, "s7_window_close_latch")

    # Fill density subtly to ~1.35 hits/s synced on spoken word beats outside stop_down
    distinct_times = sorted({round(c["t_peak_s"], 2) for c in cues_placed})
    target_hits = int(round(1.38 * dur_s))
    in_wins = lang_ts["audio_windows"]["interior_muffle_900hz"]
    for idx, w in enumerate(words):
        if len(distinct_times) >= target_hits:
            break
        wt = float(w["start"])
        if wt < 0.35 or wt > dur_s - 0.5:
            continue
        if (stop_start - 0.12) <= wt <= (stop_start + stop_dur + 0.08):
            continue
        if any(abs(wt - dt) < 0.42 for dt in distinct_times):
            continue
        snd = "sfx_tick_soft" if any(a <= wt <= b for a, b in in_wins) else "sfx_ui_blip"
        place(snd, wt, -19.5, f"word_rhythm_{idx}")
        distinct_times.append(round(wt + VISUAL_LEAD_S, 2))
        distinct_times.sort()

    return fade_edges(sfx_bus, 0.01, 0.05), cues_placed


def main() -> None:
    lang_ts = json.loads((VOICE_DIR / "timing_summary.json").read_text(encoding="utf-8"))["en"]
    manifest = json.loads((RAW_DIR / "raw_manifest.json").read_text(encoding="utf-8"))
    words = json.loads((VOICE_DIR / "words_en.json").read_text(encoding="utf-8"))["words"]

    dur_s = float(lang_ts["recommended_total_duration_s"])
    vo_clip = ffmpeg_master.load_stereo_48k(VOICE_DIR / "vo_en.wav")
    n_samples = int(round(dur_s * SR))
    vo_pad = np.zeros((n_samples, 2), dtype=np.float64)
    n_copy = min(n_samples, len(vo_clip))
    vo_pad[:n_copy] = vo_clip[:n_copy]

    amb = build_ambience_bus(lang_ts, dur_s, manifest)
    sfx, cues_placed = build_sfx_bus(lang_ts, words, dur_s, manifest)
    ten = build_tension_bus(lang_ts, dur_s)

    vo_path = AUDIO_DIR / "tmp_vo_en.wav"
    amb_path = AUDIO_DIR / "tmp_amb_en.wav"
    sfx_path = AUDIO_DIR / "tmp_sfx_en.wav"
    ten_path = AUDIO_DIR / "tmp_ten_en.wav"
    pre_path = AUDIO_DIR / "tmp_pre_en.wav"
    mix_path = AUDIO_DIR / "mix_en.wav"

    for p, arr in ((vo_path, vo_pad), (amb_path, amb), (sfx_path, sfx), (ten_path, ten)):
        sf.write(str(p), np.clip(arr, -0.99, 0.99), SR, subtype="PCM_24")

    ffmpeg_master.mix_four_buses(
        vo_wav=vo_path,
        amb_wav=amb_path,
        sfx_wav=sfx_path,
        tension_wav=ten_path,
        out_premix=pre_path,
        duration_s=dur_s,
        interior_windows=[tuple(w) for w in lang_ts["audio_windows"]["interior_muffle_900hz"]],
        stop_downs=[tuple(w) for w in lang_ts["audio_windows"]["stop_downs"]],
    )

    ln_stats = {}
    verified = {}
    for attempt_tp in (-1.6, -2.0, -2.4):
        ln_stats = ffmpeg_master.master_two_pass(pre_path, mix_path, target_i=-14.2, target_tp=attempt_tp, target_lra=5.0)
        verified = ffmpeg_master.measure_media(mix_path)
        if verified.get("true_peak_dbtp", 0.0) <= -1.3:
            break
    assert_broadcast_master(verified)

    for p in (vo_path, amb_path, sfx_path, ten_path, pre_path):
        if p.exists():
            p.unlink()

    (AUDIO_DIR / "cues_placed_en.json").write_text(json.dumps(cues_placed, indent=2), encoding="utf-8")
    report = {"en": {"mix_wav": str(mix_path), "duration_s": dur_s, "hits": len(cues_placed), **verified, "loudnorm": ln_stats}}
    (AUDIO_DIR / "master_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
