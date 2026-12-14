#!/usr/bin/env python3
"""Prepare bespoke 48 kHz Venus surface, armor, balloon, and sulfuric acid WAVs in audio/raw/ via earshot."""

from __future__ import annotations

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
ROOT = WORKSPACE_DIR / "venus_bedroom"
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
    return {
        "file": path.name,
        "sr": SR,
        "channels": x.shape[1],
        "dur_s": round(dur, 4),
        "peak_s": round(peak_idx / SR, 4),
    }


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    make_spec = {
        "sounds": [
            {"name": "bed_venus_fire", "sound": "fire/large", "dur": 16.0},
            {"name": "bed_venus_wind", "sound": "wind/gale", "dur": 16.0},
            {"name": "bed_venus_quake", "sound": "rumble/quake", "dur": 10.0},
            {"name": "bed_cloud_breeze", "sound": "wind/open", "dur": 14.0},
            {"name": "bed_cabin_hum", "sound": "space_hum/ship", "dur": 12.0},
            {"name": "foley_metal_drop", "sound": "metal/drop", "loop": False},
            {"name": "foley_break_rock", "sound": "break/rock", "loop": False},
            {"name": "foley_hit_metal", "sound": "hit/metal", "loop": False},
            {"name": "foley_shield_block", "sound": "shield/block", "loop": False},
            {"name": "foley_latch", "sound": "lock/latch", "loop": False},
            {"name": "foley_door_slide", "sound": "door/slide", "loop": False},
            {"name": "foley_air_inflate", "sound": "swell/air", "dur": 1.6, "loop": False},
            {"name": "foley_shine_match", "sound": "shine/match", "loop": False},
            {"name": "foley_explosion_far", "sound": "explosion/distant", "loop": False},
            {"name": "foley_thump_door", "sound": "thump/door", "loop": False},
            {
                "name": "foley_sub_55hz",
                "recipe": {
                    "name": "venus_sub_55hz",
                    "says": "a 55 Hz sub-bass pressure impact thump",
                    "space": "dry",
                    "layers": [
                        {"source": "sine", "hz": 55, "dur": 0.45, "decay": 0.30, "fade_in": 0.005, "fade_out": 0.06, "gain": 0},
                        {"source": "noise", "color": "brown", "dur": 0.18, "lowpass": 120, "decay": 0.12, "fade_out": 0.04, "gain": -10},
                    ],
                },
            },
        ]
    }

    missing = [s for s in make_spec["sounds"] if not (RAW_DIR / f"{s['name']}.wav").exists()]
    if missing:
        spec_path = RAW_DIR / "raw_spec.json"
        spec_path.write_text(json.dumps({"sounds": missing}, indent=2), encoding="utf-8")
        out_make = run_cmd(["earshot", "--threads", "3", "make", "--spec", str(spec_path), "-o", str(RAW_DIR)])
        print(out_make.strip())

    sfx_items = [
        ("impact/metal", "sfx_metal_crunch", 1.60, None),
        ("impact/deep", "sfx_impact_deep", 1.40, None),
        ("cut_hit/sub", "sfx_cut_sub", None, None),
        ("cut_hit/punch", "sfx_cut_punch", None, None),
        ("whoosh_fast/whip", "sfx_whip_fast", 0.36, 0.14),
        ("whoosh_big/swell", "sfx_whoosh_swell", 0.85, 0.32),
        ("pro_riser/air_gate", "sfx_riser_air", 0.90, None),
        ("riser/dark", "sfx_riser_dark", 1.10, None),
        ("pro_shimmer/m0", "sfx_shimmer_cloud", 1.40, None),
        ("pro_impact/rumble", "sfx_impact_rumble", None, None),
        ("drip/drop", "sfx_drip_drop", None, None),
        ("drip/bloop", "sfx_drip_bloop", None, None),
        ("drip/bubble", "sfx_drip_bubble", None, None),
        ("toggle/latch", "sfx_toggle_latch", None, None),
        ("toggle/on", "sfx_toggle_on", None, None),
        ("pro_pop_in/knock", "sfx_pop_knock", None, None),
        ("pro_pop_in/airy", "sfx_pop_airy", None, None),
        ("pro_pop_in/round", "sfx_pop_round", None, None),
        ("ui_pop/soft", "sfx_ui_soft", None, None),
        ("ui_pop/step", "sfx_ui_step", None, None),
        ("ui_pop/blip", "sfx_ui_blip", None, None),
        ("hover_tick/ping", "sfx_tick_ping", None, None),
        ("pro_hover_tick/soft", "sfx_tick_soft", None, None),
        ("click/snap", "sfx_click_snap", None, None),
        ("glitch/hit", "sfx_glitch_hit", None, None),
        ("pro_tap/glass", "sfx_tap_glass", None, None),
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

    manifest = {}
    for wav in sorted(RAW_DIR.glob("*.wav")):
        info = ensure_48k_wav(wav)
        if wav.stem in sfx_meta:
            info["sfx_id"] = sfx_meta[wav.stem]["id"]
        manifest[wav.stem] = info

    (RAW_DIR / "raw_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Prepared {len(manifest)} 48 kHz WAVs in {RAW_DIR}")


if __name__ == "__main__":
    main()
