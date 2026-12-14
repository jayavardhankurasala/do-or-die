#!/usr/bin/env python3
"""Build 4-bus trilingual cinema mixes (audio/mix_{en,hi,te}.wav) for mariana_bedroom."""

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

WORKSPACE_DIR = Path(r"E:\doordie\Workspace")
ROOT = WORKSPACE_DIR / "mariana_bedroom"
VOICE_DIR = ROOT / "voice"
AUDIO_DIR = ROOT / "audio"
RAW_DIR = AUDIO_DIR / "raw"

sys.path.insert(0, str(WORKSPACE_DIR))
import ffmpeg_master  # noqa: E402

SR = 48000
FPS = 30.0
# Visual leads SFX peak by 1 frame (within required 0-2 frames = 0..66.7ms)
VISUAL_LEAD_S = 1.0 / FPS  # 0.0333 s

os.environ["TEMP"] = "E:/doordie/remotion-tmp"
os.environ["TMP"] = "E:/doordie/remotion-tmp"
os.environ["EARSHOT_THREADS"] = "3"


def db2amp(db: float) -> float:
    return 10.0 ** (db / 20.0)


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


def load_raw_clip(name: str, manifest: dict) -> tuple[np.ndarray, float]:
    path = RAW_DIR / f"{name}.wav"
    if not path.exists():
        raise FileNotFoundError(f"Missing raw WAV: {path}")
    clip = ffmpeg_master.load_stereo_48k(path)
    peak_s = float(manifest[name]["peak_s"]) if name in manifest else float(np.argmax(np.max(np.abs(clip), axis=1)) / SR)
    return clip, peak_s


def loop_fill(x: np.ndarray, total_samples: int, xfade_s: float = 1.0) -> np.ndarray:
    xf = min(len(x) // 4, int(xfade_s * SR))
    step = max(1, len(x) - xf)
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


def window_env(t_axis: np.ndarray, windows: list[tuple[float, float]], fade_s: float = 0.20) -> np.ndarray:
    env = np.zeros(len(t_axis), dtype=np.float64)
    for t0, t1 in windows:
        w = np.minimum(np.clip((t_axis - t0) / fade_s, 0.0, 1.0), np.clip((t1 - t_axis) / fade_s, 0.0, 1.0))
        env = np.maximum(env, w)
    return env


def add_at(bus: np.ndarray, clip: np.ndarray, t_start_s: float, gain_db: float = 0.0, stop_window: tuple[float, float] | None = None):
    s0 = int(round(t_start_s * SR))
    g = db2amp(gain_db)
    c = fade_edges(clip, 0.003, 0.018) * g
    if s0 < 0:
        c = c[-s0:]
        s0 = 0
    if s0 >= len(bus) or len(c) == 0:
        return
    n = min(len(c), len(bus) - s0)
    seg = c[:n].copy()
    if stop_window is not None:
        sw0, sw1 = stop_window
        a0 = int(round(sw0 * SR)) - s0
        a1 = int(round(sw1 * SR)) - s0
        # Apply 5 ms cosine fades into and out of the stop_down pocket to prevent click discontinuities
        ov0 = max(0, a0)
        ov1 = min(n, a1)
        if ov1 > ov0:
            fade_n = max(1, int(round(0.005 * SR)))
            env = np.zeros(ov1 - ov0, dtype=np.float64)
            fi = min(fade_n, len(env))
            if fi > 1 and a0 >= 0:
                t_in = np.linspace(0.0, np.pi, fi)
                env[:fi] = 0.5 * (1.0 + np.cos(t_in))
            fo = min(fade_n, len(env))
            if fo > 1 and a1 <= n:
                t_out = np.linspace(0.0, np.pi, fo)
                env[-fo:] = np.maximum(env[-fo:], 0.5 * (1.0 - np.cos(t_out)))
            seg[ov0:ov1] *= env[:, None]
    bus[s0 : s0 + n] += seg


def build_ambience_bus(
    lang_ts: dict,
    duration_s: float,
    manifest: dict,
) -> np.ndarray:
    """Bus 2: Deep-ocean pressure rumble & bubbles stereo bed (raw bright; ffmpeg_master applies 900Hz muffle indoors)."""
    n_samples = int(round(duration_s * SR))
    t_axis = np.arange(n_samples) / SR

    uw, _ = load_raw_clip("bed_underwater", manifest)
    drone, _ = load_raw_clip("bed_drone_abyss", manifest)
    hum, _ = load_raw_clip("bed_space_hum", manifest)
    vent, _ = load_raw_clip("bed_vent_rumble", manifest)
    bubbles, _ = load_raw_clip("bed_bubbles", manifest)

    beats = {b["beat"]: b for b in lang_ts["beats"]}
    b4 = beats[4]
    interior_windows = [tuple(w) for w in lang_ts["audio_windows"]["interior_muffle_900hz"]]

    # Base deep underwater pressure + dark abyssal drone
    amb = loop_fill(uw, n_samples, 1.0) * db2amp(-18.5)
    amb += loop_fill(drone, n_samples, 0.8) * db2amp(-22.5)

    # Interior bathysphere low hum (only during sealed interior beats 2/3 & 5/6)
    in_env = window_env(t_axis, interior_windows, fade_s=0.25)
    amb += loop_fill(hum, n_samples, 0.8) * db2amp(-24.5) * in_env[:, None]

    # Volcanic hydrothermal vent rumble (Beat 4 outdoor orbit)
    vent_env = window_env(t_axis, [(b4["start_s"], b4["end_s"])], fade_s=0.35)
    amb += loop_fill(vent, n_samples, 0.6) * db2amp(-19.5) * vent_env[:, None]

    # Gentle stereo bubble bursts spaced across exterior + cozy aquarium views
    stop_start, stop_dur = lang_ts["audio_windows"]["stop_downs"][0]
    stop_win = (stop_start, stop_start + stop_dur)
    t_bub = 0.85
    while t_bub < duration_s - 1.2:
        if not (stop_start - 0.5 <= t_bub <= stop_start + stop_dur + 0.1):
            add_at(amb, bubbles, t_bub, gain_db=-20.5, stop_window=stop_win)
        t_bub += 3.1

    return fade_edges(amb, 0.05, 0.15)


def build_tension_bus(lang_ts: dict, duration_s: float) -> np.ndarray:
    """Bus 4: Subtle escalating tension pulse across Beats 1-5 (ffmpeg_master handles 0.35s stop_down & VO duck)."""
    n_samples = int(round(duration_s * SR))
    t_axis = np.arange(n_samples) / SR
    beats = {b["beat"]: b for b in lang_ts["beats"]}

    b2 = beats[2]
    b3 = beats[3]
    b4 = beats[4]
    b5 = beats[5]
    b6 = beats[6]

    # Gentle sub-harmonic 58 Hz + 116 Hz tension pulse modulated smoothly at ~1.6 Hz -> 2.4 Hz
    rate_hz = 1.5 + 0.8 * np.clip((t_axis - b2["start_s"]) / max(1.0, b4["end_s"] - b2["start_s"]), 0.0, 1.0)
    phase = 2.0 * np.pi * np.cumsum(rate_hz) / SR
    pulse_lfo = 0.35 + 0.65 * (0.5 * (1.0 - np.cos(phase))) ** 2

    carrier = (
        0.78 * np.sin(2.0 * np.pi * 56.0 * t_axis)
        + 0.22 * np.sin(2.0 * np.pi * 112.0 * t_axis)
    )

    # Escalation envelope: soft in Beat 1 post-crunch, rises Beat 2 -> Beat 4 peak, gentle in Beat 5, zero during stop_down, small sting in Beat 6
    env = np.zeros(n_samples, dtype=np.float64)
    env += 0.30 * window_env(t_axis, [(b2["start_s"], b2["end_s"])], fade_s=0.40)
    env += 0.50 * window_env(t_axis, [(b3["start_s"], b3["end_s"])], fade_s=0.40)
    env += 0.80 * window_env(t_axis, [(b4["start_s"], b4["end_s"])], fade_s=0.40)
    env += 0.35 * window_env(t_axis, [(b5["start_s"], b5["end_s"])], fade_s=0.35)
    # After stop_down, tiny low presence under Beat 6 twist until bonk
    stop_start, stop_dur = lang_ts["audio_windows"]["stop_downs"][0]
    env += 0.28 * window_env(t_axis, [(stop_start + stop_dur + 0.05, b6["end_s"] - 0.3)], fade_s=0.12)

    sig = (carrier * pulse_lfo * env * db2amp(-22.5))
    # Subtle stereo width via tiny 4ms Haas offset on L/R
    delay = int(0.004 * SR)
    stereo = np.column_stack([sig, np.concatenate([np.zeros(delay), sig[:-delay]])])
    return fade_edges(stereo, 0.08, 0.15)


def build_sfx_bus(
    lang: str,
    lang_ts: dict,
    words: list[dict],
    duration_s: float,
    manifest: dict,
    density_mode: str = "legacy",
) -> tuple[np.ndarray, list[dict]]:
    """Bus 3: Dense earshot foley (1.3-1.5 hits/s) peak-aligned 0-2 frames AFTER visual cues."""
    n_samples = int(round(duration_s * SR))
    sfx_bus = np.zeros((n_samples, 2), dtype=np.float64)

    beats = {b["beat"]: b for b in lang_ts["beats"]}
    b1, b2, b3, b4, b5, b6 = beats[1], beats[2], beats[3], beats[4], beats[5], beats[6]

    stop_start, stop_dur = lang_ts["audio_windows"]["stop_downs"][0]
    stop_win = (stop_start, stop_start + stop_dur)

    cues_placed: list[dict] = []
    cache: dict[str, tuple[np.ndarray, float]] = {}

    def get_clip(name: str) -> tuple[np.ndarray, float]:
        if name not in cache:
            cache[name] = load_raw_clip(name, manifest)
        return cache[name]

    def place(name: str, t_visual: float, gain_db: float, role: str, lead_s: float = VISUAL_LEAD_S, group_id: str | None = None):
        clip, peak_s = get_clip(name)
        t_peak = t_visual + lead_s
        t_start = t_peak - peak_s
        # Enforce clean 0.35s stop_down pocket before Beat 6 twist
        if (stop_start - 0.04) <= t_peak <= (stop_start + stop_dur + 0.01):
            return
        if (stop_start - 0.02) <= t_start <= (stop_start + stop_dur):
            return
        if t_peak < 0.02 or t_peak > duration_s - 0.04:
            return
        add_at(sfx_bus, clip, t_start, gain_db=gain_db, stop_window=stop_win)
        cues_placed.append({
            "role": role,
            "sound": name,
            "group_id": group_id or f"{role}@{t_visual:.3f}",
            "t_visual_s": round(t_visual, 4),
            "visual_lead_ms": round(lead_s * 1000.0, 2),
            "t_peak_s": round(t_peak, 4),
            "peak_s": round(peak_s, 4),
            "t_start_s": round(t_start, 4),
            "gain_db": gain_db,
        })

    # === BEAT 1: Hook + Ocean Floor Drop + Metal Crunch + 16,000 PSI ===
    c1 = b1["cues"]
    drop_t = float(c1["bedroom_drop_s"])
    crunch_t = float(c1["crunch_start_s"])
    crunch_end_t = float(c1["crunch_end_s"])
    psi_t = float(c1["psi_card_start_s"])

    place("sfx_whoosh_drop", drop_t, -6.5, "b1_drop_whoosh", lead_s=0.033, group_id="b1_drop")
    place("sfx_impact_deep", drop_t + 0.14, -5.0, "b1_ocean_floor_land", lead_s=0.033, group_id="b1_floor_land")
    place("foley_sub_55hz", drop_t + 0.14, -4.5, "b1_sub_55hz_land", lead_s=0.033, group_id="b1_floor_land")
    place("foley_sonar_ping", drop_t + 0.55, -13.0, "b1_sonar_ping", lead_s=0.033)
    place("sfx_pop_knock", drop_t + 0.90, -13.5, "b1_depth_badge_pop", lead_s=0.033)

    # Metallic crunch flattening bedroom
    place("sfx_whip_fast", max(0.2, crunch_t - 0.18), -8.0, "b1_crush_whip", lead_s=0.033)
    place("sfx_metal_crunch", crunch_t, -3.5, "b1_metal_crunch", lead_s=0.033, group_id="b1_crunch")
    place("foley_metal_drop", crunch_t + 0.02, -6.5, "b1_metal_drop", lead_s=0.033, group_id="b1_crunch")
    place("foley_sub_55hz", crunch_t, -3.5, "b1_crunch_sub55", lead_s=0.033, group_id="b1_crunch")
    place("foley_break_rock", crunch_t + 0.25, -10.5, "b1_rock_crush", lead_s=0.033)
    place("sfx_cut_punch", crunch_end_t, -7.5, "b1_crush_settle", lead_s=0.033)

    # 16,000 PSI alert + PiP card
    place("sfx_glitch_hit", psi_t, -10.5, "b1_psi_alert", lead_s=0.033, group_id="b1_psi")
    place("sfx_pop_knock", psi_t + 0.04, -10.5, "b1_psi_card_pop", lead_s=0.033, group_id="b1_psi")
    place("sfx_cut_sub", psi_t + 0.04, -9.0, "b1_psi_sub", lead_s=0.033, group_id="b1_psi")
    place("sfx_tick_ping", psi_t + 0.85, -16.0, "b1_psi_tick", lead_s=0.033)

    # === BEAT 2: Bathysphere Cutaway (titanium sphere + acrylic dome + warm lamp) ===
    place("sfx_whip_rev", b2["start_s"], -7.5, "b2_cutaway_whip", lead_s=0.033, group_id="b2_enter")
    place("sfx_pop_airy", b2["start_s"] + 0.12, -11.0, "b2_header_pop", lead_s=0.033)
    b2_span = b2["end_s"] - b2["start_s"]
    place("foley_shield_block", b2["start_s"] + 0.22 * b2_span, -9.5, "b2_titanium_shell", lead_s=0.033)
    place("foley_hit_metal", b2["start_s"] + 0.42 * b2_span, -11.5, "b2_titanium_bolt", lead_s=0.033)
    place("foley_door_slide", b2["start_s"] + 0.62 * b2_span, -11.0, "b2_acrylic_dome_seal", lead_s=0.033)
    place("sfx_shimmer_lamp", b2["start_s"] + 0.80 * b2_span, -17.5, "b2_warm_lamp_glow", lead_s=0.033)

    # === BEAT 3: Life Support Under Floor (bolts, O2 tanks & hiss, CO2 scrubber bubbles) ===
    c3 = b3["cues"]
    bolt_t = float(c3["bolt_tanks_start_s"])
    bolt_end = float(c3["bolt_tanks_end_s"])
    place("sfx_whoosh_swell", b3["start_s"], -8.5, "b3_crane_down", lead_s=0.033, group_id="b3_crane")
    place("sfx_sub_drop", b3["start_s"] + 0.04, -10.5, "b3_crane_sub", lead_s=0.033, group_id="b3_crane")
    place("sfx_pop_round", b3["start_s"] + 0.30, -11.5, "b3_header_pop", lead_s=0.033)
    place("foley_o2_valve", b3["start_s"] + 1.45, -12.0, "b3_o2_warning_valve", lead_s=0.033)

    # Hydraulic bolt clanks + O2 tank hiss + scrubber bubbles
    place("foley_latch", bolt_t, -7.5, "b3_bolt_clank_1", lead_s=0.033)
    place("sfx_toggle_latch", bolt_t + 0.55, -11.5, "b3_bolt_latch_2", lead_s=0.033)
    place("foley_hit_metal", bolt_t + 1.15, -11.0, "b3_bolt_clank_3", lead_s=0.033)
    place("foley_o2_hiss", bolt_t + 1.65, -12.5, "b3_o2_hiss", lead_s=0.033)
    place("sfx_drip_bubble", bolt_t + 2.25, -13.5, "b3_scrubber_bubble_1", lead_s=0.033)
    place("sfx_drip_bloop", min(bolt_end, bolt_t + 2.95), -13.0, "b3_scrubber_bubble_2", lead_s=0.033)
    place("sfx_toggle_on", min(b3["end_s"] - 0.35, bolt_end + 0.25), -12.5, "b3_airflow_lock", lead_s=0.033)

    # === BEAT 4: Geothermal Vent + Armored Power Cable ===
    c4 = b4["cues"]
    cable_t = float(c4["cable_hook_start_s"])
    cable_end = float(c4["cable_hook_end_s"])
    place("sfx_whip_fast", b4["start_s"], -7.5, "b4_orbit_out_whip", lead_s=0.033)
    place("foley_sonar_ping", b4["start_s"] + 0.35, -14.0, "b4_abyss_sonar", lead_s=0.033)
    place("sfx_pop_knock", b4["start_s"] + 0.55, -11.5, "b4_header_pop", lead_s=0.033)

    # Freezing / solar panel fail ticks
    b4_mid = b4["start_s"] + 0.32 * (cable_t - b4["start_s"])
    place("sfx_tick_ping", b4_mid, -15.5, "b4_temp_badge_tick", lead_s=0.033)
    place("sfx_ui_step", b4_mid + 1.35, -14.5, "b4_solar_fail_pop", lead_s=0.033)

    # Volcanic vent burst & rumble before cable hook
    vent_t = max(b4["start_s"] + 2.2, cable_t - 1.8)
    place("foley_explosion_far", vent_t, -9.5, "b4_vent_eruption", lead_s=0.033)
    place("sfx_impact_rumble", vent_t + 0.70, -10.5, "b4_vent_rumble_hit", lead_s=0.033)

    # Cable hook riser -> armored snap -> electrical power-up
    place("sfx_riser_dark", max(b4["start_s"] + 1.0, cable_t - 0.15), -12.0, "b4_cable_riser", lead_s=0.033)
    place("foley_latch", cable_t + 0.15, -7.0, "b4_cable_latch", lead_s=0.033, group_id="b4_cable_snap")
    place("sfx_zap_cable", cable_t + 0.18, -9.5, "b4_cable_zap", lead_s=0.033, group_id="b4_cable_snap")
    place("foley_sub_55hz", cable_t + 0.18, -6.5, "b4_cable_sub55", lead_s=0.033, group_id="b4_cable_snap")
    place("sfx_shimmer_lamp", min(b4["end_s"] - 0.5, cable_end + 0.25), -15.5, "b4_golden_power_shimmer", lead_s=0.033)

    # === BEAT 5: Cozy Abyss + Anglerfish ===
    b5_span = b5["end_s"] - b5["start_s"]
    place("sfx_swish_swim", b5["start_s"] + 0.08, -11.5, "b5_push_in_swish", lead_s=0.033)
    place("sfx_ui_soft", b5["start_s"] + 0.45, -14.5, "b5_cozy_headphones", lead_s=0.033)
    place("sfx_drip_bubble", b5["start_s"] + 0.52 * b5_span, -15.0, "b5_anglerfish_pass_bubble", lead_s=0.033)
    place("sfx_swish_swim", b5["start_s"] + 0.72 * b5_span, -14.0, "b5_anglerfish_glide", lead_s=0.033)

    # === BEAT 6: 0.35s Stop-Down -> Phone Popup -> Blank Stare -> Comic Glass Bonk ===
    c6 = b6["cues"]
    phone_t = float(c6["phone_popup_s"])
    bonk_t = float(c6["anglerfish_bonk_s"])

    # Phone notification right after stop_down!
    place("sfx_phone_ding", phone_t, -9.5, "b6_phone_ding", lead_s=0.033, group_id="b6_phone")
    place("sfx_glitch_hit", phone_t + 0.04, -10.5, "b6_order_cancelled_alert", lead_s=0.033, group_id="b6_phone")
    place("sfx_pop_airy", phone_t + 0.05, -11.5, "b6_phone_popup", lead_s=0.033, group_id="b6_phone")

    # Comedic stare beat ticks
    if bonk_t - phone_t > 1.8:
        place("sfx_drip_drop", phone_t + 1.35, -15.5, "b6_blank_stare_drop", lead_s=0.033)
        place("sfx_tick_soft", phone_t + 2.55, -17.0, "b6_late_readout_tick", lead_s=0.033)

    # Comic anglerfish glass bonk + thud!
    place("foley_glass_knock", bonk_t, -4.5, "b6_anglerfish_glass_bonk", lead_s=0.033, group_id="b6_bonk")
    place("sfx_tap_glass", bonk_t, -5.5, "b6_anglerfish_tap_glass", lead_s=0.033, group_id="b6_bonk")
    place("foley_thump_door", bonk_t + 0.01, -4.0, "b6_anglerfish_thud", lead_s=0.033, group_id="b6_bonk")
    place("sfx_pop_boop", bonk_t + 0.02, -7.5, "b6_anglerfish_comic_boop", lead_s=0.033, group_id="b6_bonk")
    place("foley_sub_55hz", bonk_t + 0.01, -5.0, "b6_bonk_sub55", lead_s=0.033, group_id="b6_bonk")

    # === Density Regulator: keep distinct rhythmic foley hits at 1.40 hits/s (within 1.3-1.5 hits/s) ===
    target_hits = int(round(1.40 * duration_s))
    distinct_groups = {c["group_id"] for c in cues_placed}
    distinct_times = sorted({round(c["t_peak_s"], 2) for c in cues_placed})

    in_wins = lang_ts["audio_windows"]["interior_muffle_900hz"]

    def is_interior(t: float) -> bool:
        return any(w0 <= t <= w1 for w0, w1 in in_wins)

    out_palette = ["sfx_drip_bubble", "sfx_tick_ping", "sfx_ui_blip", "foley_glass_tap", "sfx_drip_drop"]
    in_palette = ["sfx_tick_soft", "sfx_click_snap", "sfx_ui_soft", "sfx_toggle_on", "sfx_ui_step"]

    cand_times = []
    for idx, w in enumerate(words):
        wt = float(w["start"])
        if wt < 0.35 or wt > duration_s - 0.35:
            continue
        if (stop_start - 0.14) <= wt <= (stop_start + stop_dur + 0.08):
            continue
        cand_times.append((wt, len(w["text"])))

    # Add sub-beat grid candidates (every 0.45s) as fallback in sparse regions (still outside stop_down)
    t_grid = 0.60
    while t_grid < duration_s - 0.40:
        if not ((stop_start - 0.14) <= t_grid <= (stop_start + stop_dur + 0.08)):
            cand_times.append((round(t_grid, 3), 4))
        t_grid += 0.45

    if density_mode == "motivated":
        # Opt-in motivated mode: replace quiet word ticks with motivated physical foley >= -14 dB to >= 1.2 hits/s
        mot_target = max(int(round(1.25 * duration_s)), len({c["group_id"] for c in cues_placed if c["role"] != "word_rhythm_tick"}))
        mot_palette = ["foley_latch", "foley_hit_metal", "sfx_pop_knock", "sfx_drip_bubble", "foley_glass_tap"]
        mot_groups = {c["group_id"] for c in cues_placed if c["role"] != "word_rhythm_tick"}
        for min_gap in (0.65, 0.45, 0.30, 0.20):
            if len(mot_groups) >= mot_target:
                break
            for idx, (wt, wlen) in enumerate(cand_times):
                if len(mot_groups) >= mot_target:
                    break
                if any(abs(wt + VISUAL_LEAD_S - dt) < min_gap for dt in distinct_times):
                    continue
                pal = in_palette if is_interior(wt) else mot_palette
                snd = pal[(idx + wlen) % len(pal)]
                gid = f"mot@{wt:.3f}"
                place(snd, wt, -13.5, "motivated_physical_accent", lead_s=VISUAL_LEAD_S, group_id=gid)
                mot_groups.add(gid)
                distinct_groups.add(gid)
                distinct_times.append(round(wt + VISUAL_LEAD_S, 2))
                distinct_times.sort()
    else:
        for min_gap in (0.50, 0.32, 0.20, 0.14):
            if len(distinct_groups) >= target_hits:
                break
            for idx, (wt, wlen) in enumerate(cand_times):
                if len(distinct_groups) >= target_hits:
                    break
                if any(abs(wt + VISUAL_LEAD_S - dt) < min_gap for dt in distinct_times):
                    continue
                pal = in_palette if is_interior(wt) else out_palette
                snd = pal[(idx + wlen) % len(pal)]
                gid = f"rhythm@{wt:.3f}"
                place(snd, wt, -19.5, "word_rhythm_tick", lead_s=VISUAL_LEAD_S, group_id=gid)
                distinct_groups.add(gid)
                distinct_times.append(round(wt + VISUAL_LEAD_S, 2))
                distinct_times.sort()

    return sfx_bus, cues_placed


def build_language(lang: str, timing_summary: dict, manifest: dict, density_mode: str = "legacy") -> dict:
    lang_ts = timing_summary[lang]
    vo_wav = VOICE_DIR / f"vo_{lang}.wav"
    words_json = VOICE_DIR / f"words_{lang}.json"
    words_data = json.loads(words_json.read_text(encoding="utf-8"))
    words = words_data["words"]

    duration_s = float(lang_ts["recommended_total_duration_s"])
    # If cues_{lang}.json exists from @scene-3d and is close/longer, align duration so mux -shortest never clips
    cues_path = ROOT / f"cues_{lang}.json"
    if cues_path.exists():
        try:
            c_dur = float(json.loads(cues_path.read_text(encoding="utf-8")).get("duration", 0.0))
            if abs(c_dur - duration_s) <= 2.5 and c_dur > duration_s:
                duration_s = c_dur
        except Exception:
            pass

    amb_bus = build_ambience_bus(lang_ts, duration_s, manifest)
    ten_bus = build_tension_bus(lang_ts, duration_s)
    sfx_bus, cues_placed = build_sfx_bus(lang, lang_ts, words, duration_s, manifest, density_mode=density_mode)

    tmp_amb = AUDIO_DIR / f"tmp_amb_{lang}.wav"
    tmp_sfx = AUDIO_DIR / f"tmp_sfx_{lang}.wav"
    tmp_ten = AUDIO_DIR / f"tmp_ten_{lang}.wav"
    premix_wav = AUDIO_DIR / f"premix_{lang}.wav"
    mix_wav = AUDIO_DIR / f"mix_{lang}.wav"

    sf.write(str(tmp_amb), amb_bus.astype(np.float32), SR, subtype="PCM_24")
    sf.write(str(tmp_sfx), sfx_bus.astype(np.float32), SR, subtype="PCM_24")
    sf.write(str(tmp_ten), ten_bus.astype(np.float32), SR, subtype="PCM_24")

    interior_windows = [tuple(w) for w in lang_ts["audio_windows"]["interior_muffle_900hz"]]
    stop_downs = [tuple(s) for s in lang_ts["audio_windows"]["stop_downs"]]

    ffmpeg_master.mix_four_buses(
        vo_wav=vo_wav,
        amb_wav=tmp_amb,
        sfx_wav=tmp_sfx,
        tension_wav=tmp_ten,
        out_premix=premix_wav,
        duration_s=duration_s,
        interior_windows=interior_windows,
        stop_downs=stop_downs,
    )

    # 2-pass loudnorm targeting -14.2 LUFS and <= -1.4 dBTP pre-AAC (leaves clean AAC headroom for -1.0 dBTP MP4)
    ln_stats = {}
    verified = {}
    for tp_try in (-1.6, -2.0, -2.4):
        ln_stats = ffmpeg_master.master_two_pass(premix_wav, mix_wav, target_i=-14.2, target_tp=tp_try, target_lra=7.0)
        verified = ffmpeg_master.measure_media(mix_wav)
        if verified.get("true_peak_dbtp") is not None and verified["true_peak_dbtp"] <= -1.4:
            break

    # Cleanup temp intermediates
    for p in (tmp_amb, tmp_sfx, tmp_ten, premix_wav):
        if p.exists():
            p.unlink()

    distinct_hits = len({c["group_id"] for c in cues_placed})
    motivated_hits = len({c["group_id"] for c in cues_placed if c.get("role") != "word_rhythm_tick"})
    filler_hits = len({c["group_id"] for c in cues_placed if c.get("role") == "word_rhythm_tick"})
    total_events = len(cues_placed)
    distinct_density = round(distinct_hits / duration_s, 3)
    motivated_hits_per_s = round(motivated_hits / duration_s, 3)
    filler_hits_per_s = round(filler_hits / duration_s, 3)

    cues_out = {
        "lang": lang,
        "duration_s": duration_s,
        "density_mode": density_mode,
        "distinct_hits": distinct_hits,
        "motivated_hits": motivated_hits,
        "filler_hits": filler_hits,
        "total_layer_placements": total_events,
        "distinct_hits_per_s": distinct_density,
        "motivated_hits_per_s": motivated_hits_per_s,
        "filler_hits_per_s": filler_hits_per_s,
        "interior_muffle_900hz": interior_windows,
        "stop_downs": stop_downs,
        "cues": sorted(cues_placed, key=lambda x: x["t_peak_s"]),
    }
    (AUDIO_DIR / f"cues_placed_{lang}.json").write_text(json.dumps(cues_out, indent=2), encoding="utf-8")

    return {
        "lang": lang,
        "mix_wav": str(mix_wav),
        "duration_s": duration_s,
        "density_mode": density_mode,
        "distinct_hits": distinct_hits,
        "distinct_hits_per_s": distinct_density,
        "motivated_hits_per_s": motivated_hits_per_s,
        "filler_hits_per_s": filler_hits_per_s,
        "total_layer_placements": total_events,
        "integrated_lufs": verified.get("integrated_lufs"),
        "true_peak_dbtp": verified.get("true_peak_dbtp"),
        "lra_lu": verified.get("lra_lu"),
        "loudnorm": ln_stats,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", nargs="+", default=["en", "hi", "te"], choices=["en", "hi", "te"])
    ap.add_argument("--density-mode", choices=["legacy", "motivated"], default="legacy")
    args = ap.parse_args()

    timing_summary = json.loads((VOICE_DIR / "timing_summary.json").read_text(encoding="utf-8"))
    manifest = json.loads((RAW_DIR / "raw_manifest.json").read_text(encoding="utf-8"))

    report = {}
    for lang in args.langs:
        print(f"=== Building 4-bus mix for {lang} ===")
        res = build_language(lang, timing_summary, manifest, density_mode=args.density_mode)
        report[lang] = res
        print(
            f"[{lang}] {res['mix_wav']} | dur={res['duration_s']}s | "
            f"hits={res['distinct_hits']} ({res['distinct_hits_per_s']}/s) | "
            f"I={res['integrated_lufs']} LUFS | TP={res['true_peak_dbtp']} dBTP | LRA={res['lra_lu']} LU"
        )

    (AUDIO_DIR / "master_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\nSaved audio/master_report.json")


if __name__ == "__main__":
    main()
