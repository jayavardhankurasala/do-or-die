#!/usr/bin/env python3
"""Prepare all 48 kHz deep-sea & bedroom foley WAVs in audio/raw/ using earshot."""

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

WORKSPACE_DIR = Path(__file__).resolve().parent.parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.paths import configure_temp_env  # noqa: E402

SR = 48000
ROOT = WORKSPACE_DIR / "mariana_bedroom"
RAW_DIR = ROOT / "audio" / "raw"

ENV = configure_temp_env(os.environ.copy())


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, env=ENV, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
    return res.stdout


def ensure_48k_wav(path: Path) -> dict:
    x, sr = sf.read(str(path), always_2d=True, dtype="float64")
    if sr != SR:
        g = math.gcd(SR, sr)
        x = signal.resample_poly(x, SR // g, sr // g, axis=0)
        sf.write(str(path), x.astype(np.float32), SR, subtype="PCM_24")
    dur = len(x) / SR
    peak_idx = int(np.argmax(np.max(np.abs(x), axis=1)))
    return {"file": path.name, "sr": SR, "channels": x.shape[1], "dur_s": round(dur, 4), "peak_s": round(peak_idx / SR, 4)}


def main():
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Batch all `earshot make` sounds in ONE spec call (avoids repeated startup)
    make_spec = {
        "sounds": [
            {"name": "bed_underwater", "sound": "underwater/deep", "dur": 20.0},
            {"name": "bed_bubbles", "sound": "bubble/rise", "loop": False},
            {"name": "bed_drone_abyss", "sound": "drone/dark", "dur": 10.0},
            {"name": "bed_space_hum", "sound": "space_hum/ship", "dur": 12.0},
            {"name": "bed_vent_rumble", "sound": "rumble/quake", "dur": 6.0},
            {"name": "bed_tension_pulse", "sound": "sub/swell", "dur": 4.0, "loop": False},
            {"name": "foley_metal_drop", "sound": "metal/drop", "loop": False},
            {"name": "foley_break_rock", "sound": "break/rock", "loop": False},
            {"name": "foley_sonar_ping", "sound": "note/metal_ping", "dur": 1.6, "loop": False},
            {"name": "foley_latch", "sound": "lock/latch", "loop": False},
            {"name": "foley_door_slide", "sound": "door/slide", "loop": False},
            {"name": "foley_hit_metal", "sound": "hit/metal", "loop": False},
            {"name": "foley_shield_block", "sound": "shield/block", "loop": False},
            {"name": "foley_o2_hiss", "sound": "swell/air", "dur": 1.4, "loop": False},
            {"name": "foley_o2_valve", "sound": "bottle/open", "loop": False},
            {"name": "foley_explosion_far", "sound": "explosion/distant", "loop": False},
            {"name": "foley_glass_knock", "sound": "glass/knock", "loop": False},
            {"name": "foley_glass_tap", "sound": "glass/tap", "loop": False},
            {"name": "foley_shine_match", "sound": "shine/match", "loop": False},
            {"name": "foley_thump_door", "sound": "thump/door", "loop": False},
            # Pure 55 Hz sub-bass impact recipe (clean fade_out)
            {
                "name": "foley_sub_55hz",
                "recipe": {
                    "name": "sub_55hz_thump",
                    "says": "a 55 Hz sub-bass pressure thump",
                    "space": "dry",
                    "layers": [
                        {"source": "sine", "hz": 55, "dur": 0.45, "decay": 0.30, "fade_in": 0.005, "fade_out": 0.06, "gain": 0},
                        {"source": "noise", "color": "brown", "dur": 0.18, "lowpass": 120, "decay": 0.12, "fade_out": 0.04, "gain": -10},
                    ],
                },
            },
        ]
    }
    spec_items = make_spec["sounds"]
    missing_make = [
        item for item in spec_items
        if not (RAW_DIR / f"{item['name']}.wav").exists()
    ]
    if missing_make:
        spec_path = RAW_DIR / "raw_spec.json"
        spec_path.write_text(json.dumps({"sounds": missing_make}, indent=2), encoding="utf-8")
        out_make = run_cmd(["earshot", "--threads", "3", "make", "--spec", str(spec_path), "-o", str(RAW_DIR)])
        print("=== earshot make --spec ===")
        print(out_make.strip())

    # 2. Render shipped bank SFX at 48 kHz via `earshot sfx render`
    sfx_items = [
        ("whoosh_big/thump_deep", "sfx_whoosh_drop", 0.85, 0.35),
        ("impact/metal", "sfx_metal_crunch", 1.80, None),
        ("impact/deep", "sfx_impact_deep", 1.60, None),
        ("cut_hit/sub", "sfx_cut_sub", None, None),
        ("cut_hit/punch", "sfx_cut_punch", None, None),
        ("pro_sub_drop/low", "sfx_sub_drop", 1.10, None),
        ("whoosh_fast/whip", "sfx_whip_fast", 0.36, 0.14),
        ("whoosh_fast/reverse", "sfx_whip_rev", 0.36, 0.22),
        ("whoosh_big/swell", "sfx_whoosh_swell", 0.72, 0.30),
        ("swish/soft", "sfx_swish_swim", 0.65, 0.30),
        ("drip/bubble", "sfx_drip_bubble", None, None),
        ("drip/bloop", "sfx_drip_bloop", None, None),
        ("drip/drop", "sfx_drip_drop", None, None),
        ("toggle/latch", "sfx_toggle_latch", None, None),
        ("toggle/on", "sfx_toggle_on", None, None),
        ("pro_impact/rumble", "sfx_impact_rumble", None, None),
        ("pro_logo_sting/zap_bloom", "sfx_zap_cable", 0.85, None),
        ("riser/dark", "sfx_riser_dark", 1.10, None),
        ("pro_riser/air_gate", "sfx_riser_air", 0.70, None),
        ("pro_shimmer/m0", "sfx_shimmer_lamp", 1.40, None),
        ("pro_pop_in/knock", "sfx_pop_knock", None, None),
        ("pro_pop_in/airy", "sfx_pop_airy", None, None),
        ("pro_pop_in/round", "sfx_pop_round", None, None),
        ("ui_pop/soft", "sfx_ui_soft", None, None),
        ("ui_pop/step", "sfx_ui_step", None, None),
        ("ui_pop/blip", "sfx_ui_blip", None, None),
        ("hover_tick/ping", "sfx_tick_ping", None, None),
        ("pro_hover_tick/soft", "sfx_tick_soft", None, None),
        ("click/snap", "sfx_click_snap", None, None),
        ("pro_notify/ding_1822", "sfx_sonar_ting", None, None),
        ("pro_notify/ding_2045", "sfx_phone_ding", None, None),
        ("glitch/hit", "sfx_glitch_hit", None, None),
        ("pro_tap/glass", "sfx_tap_glass", None, None),
        ("pro_pop/boop", "sfx_pop_boop", None, None),
    ]

    sfx_meta = {}
    for sid, name, dur, apex in sfx_items:
        out_wav = RAW_DIR / f"{name}.wav"
        if out_wav.exists() and out_wav.stat().st_size > 1000:
            sfx_meta[name] = {"id": sid}
            continue
        cmd = ["earshot", "--threads", "3", "sfx", "render", sid, "-o", str(out_wav), "--sr", "48000", "--json"]
        if dur is not None:
            cmd.extend(["--dur", f"{dur:.3f}"])
        if apex is not None:
            cmd.extend(["--apex", f"{apex:.3f}"])
        stdout = run_cmd(cmd)
        data = json.loads(stdout[stdout.find("{") :])
        sfx_meta[name] = {"id": sid, "peak_s": data.get("peak_s"), "dur_s": data.get("dur_s")}

    # 3. Verify all WAVs are 48 kHz and build raw_manifest.json
    manifest = {}
    for wav in sorted(RAW_DIR.glob("*.wav")):
        info = ensure_48k_wav(wav)
        if wav.stem in sfx_meta:
            info["sfx_id"] = sfx_meta[wav.stem]["id"]
        manifest[wav.stem] = info

    (RAW_DIR / "raw_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nPrepared {len(manifest)} 48 kHz WAVs in {RAW_DIR}")


if __name__ == "__main__":
    main()
