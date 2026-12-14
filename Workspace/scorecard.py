#!/usr/bin/env python3
"""Closed-loop @verifier scorecard combining full-frame telemetry, spectral onsets, and ebur128 loudness."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

import analyze_all_frames  # noqa: E402
from lib.audio_utils import measure_media  # noqa: E402
from lib.config import resolve_target_langs  # noqa: E402
from lib.paths import EXPORTS_DIR, TMP_DIR, configure_temp_env  # noqa: E402


def _rate_band(val: float | None, pass_rng: tuple[float, float], warn_rng: tuple[float, float]) -> str:
    if val is None:
        return "fail"
    if pass_rng[0] <= val <= pass_rng[1]:
        return "pass"
    if warn_rng[0] <= val <= warn_rng[1]:
        return "warn"
    return "fail"


def evaluate_scorecard(telemetry: dict, loudness: dict) -> dict:
    """Evaluate extracted visual/audio metrics against Style A calibrated reference bands."""
    ms = telemetry["motion_summary"]
    cs = telemetry["caption_summary"]
    vs = telemetry.get("visual_summary", {})
    aus = telemetry.get("audio_summary", {})

    metrics = {
        "caption_hold_median_ms": {
            "value": cs.get("hold_per_word_median_ms"),
            "target": "233-267 ms (pass 180-360 ms)",
            "status": _rate_band(cs.get("hold_per_word_median_ms"), (180.0, 360.0), (140.0, 500.0)),
        },
        "caption_pop_settle_frames": {
            "value": cs.get("bounce_settle_median_frames"),
            "target": "1-2 f (pass <= 3 f)",
            "status": _rate_band(cs.get("bounce_settle_median_frames"), (0.5, 3.0), (0.0, 5.0)),
        },
        "whip_pans_count": {
            "value": ms.get("whip_pans_count"),
            "target": ">= 2 bursts",
            "status": _rate_band(ms.get("whip_pans_count"), (2.0, 999.0), (1.0, 999.0)),
        },
        "hold_frames_pct": {
            "value": ms.get("hold_frames_pct"),
            "target": "<= 35% (Style A dynamic pacing)",
            "status": _rate_band(ms.get("hold_frames_pct"), (0.0, 35.0), (0.0, 60.0)),
        },
        "strong_sfx_per_s": {
            "value": aus.get("strong_sfx_per_s"),
            "onset_per_s": aus.get("onset_per_s"),
            "target": ">= 0.40 strong SFX/s (full density 1.3-1.5 hits/s)",
            "status": _rate_band(aus.get("strong_sfx_per_s"), (0.40, 20.0), (0.20, 20.0)),
        },
        "integrated_lufs": {
            "value": loudness.get("integrated_lufs"),
            "target": "-14.2 +/- 0.3 LUFS",
            "status": _rate_band(loudness.get("integrated_lufs"), (-14.5, -13.9), (-15.0, -13.4)),
        },
        "true_peak_dbtp": {
            "value": loudness.get("true_peak_dbtp"),
            "target": "<= -1.0 dBTP",
            "status": _rate_band(loudness.get("true_peak_dbtp"), (-30.0, -1.0), (-30.0, -0.5)),
        },
        "lra_lu": {
            "value": loudness.get("lra_lu"),
            "target": "1.0-6.5 LU",
            "status": _rate_band(loudness.get("lra_lu"), (1.0, 6.5), (0.5, 9.0)),
        },
        "caption_band_from_bottom_pct": {
            "value": vs.get("caption_band_from_bottom_pct"),
            "target": "31.5% +/- 6.5%",
            "status": _rate_band(vs.get("caption_band_from_bottom_pct"), (25.0, 38.0), (18.0, 45.0)),
        },
        "ink_pixel_share_pct": {
            "value": vs.get("ink_pixel_share_pct"),
            "target": ">= 1.5% (Style A cel outlines)",
            "status": _rate_band(vs.get("ink_pixel_share_pct"), (1.5, 40.0), (0.8, 40.0)),
        },
    }

    counts = {
        s: sum(1 for m in metrics.values() if m["status"] == s)
        for s in ("pass", "warn", "fail")
    }
    overall = "fail" if counts["fail"] > 0 else ("warn" if counts["warn"] > 0 else "pass")
    return {
        "overall": overall,
        "counts": counts,
        "metrics": metrics,
        "duration_s": telemetry["meta"]["duration_s"],
        "resolution": f"{telemetry['meta']['width']}x{telemetry['meta']['height']}",
        "avg_fps": telemetry["meta"]["avg_fps"],
    }


def score_export(slug: str, lang: str) -> dict:
    """Dump frames sequentially to remotion-tmp, compute telemetry + loudness, and always clean temp."""
    configure_temp_env()
    mp4_path = EXPORTS_DIR / f"{slug}_{lang}.mp4"
    if not mp4_path.exists():
        raise FileNotFoundError(f"Missing exported video: {mp4_path}")

    frames_tmp = TMP_DIR / f"scorecard_{slug}_{lang}"
    if frames_tmp.exists():
        shutil.rmtree(frames_tmp, ignore_errors=True)
    frames_tmp.mkdir(parents=True, exist_ok=True)
    try:
        res = subprocess.run(
            ["ffmpeg", "-hide_banner", "-y", "-i", str(mp4_path), "-fps_mode", "passthrough", "-q:v", "3", str(frames_tmp / "frame_%06d.jpg")],
            check=False,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"ffmpeg frame extract failed: {res.stderr}")
        telemetry = analyze_all_frames.analyze_video(
            f"{slug}_{lang}",
            {},
            vid_path=mp4_path,
            frames_dir=frames_tmp,
        )
        loudness = measure_media(mp4_path)
    finally:
        shutil.rmtree(frames_tmp, ignore_errors=True)

    card = evaluate_scorecard(telemetry, loudness)
    card["slug"] = slug
    card["lang"] = lang
    card["file"] = str(mp4_path)

    qa_dir = WORKSPACE_DIR / slug / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    out_path = qa_dir / f"scorecard_{lang}.json"
    out_path.write_text(json.dumps(card, indent=2), encoding="utf-8")
    return card


def main() -> int:
    ap = argparse.ArgumentParser(description="Closed-loop @verifier Style A + Audio Scorecard")
    ap.add_argument("--slug", required=True, help="Episode slug (reads Exports/<slug>_<lang>.mp4)")
    ap.add_argument("--langs", default=None, help="Comma-separated languages (default: ENABLED_LANGS).")
    ap.add_argument("--all-langs", action="store_true", help="Score all languages (en,hi,te).")
    ap.add_argument("--strict", action="store_true", help="Exit non-zero if any metric status is 'fail'")
    args = ap.parse_args()

    langs = resolve_target_langs(args.langs, all_langs=args.all_langs)
    any_fail = False
    for lang in langs:
        card = score_export(args.slug, lang)
        if card["overall"] == "fail":
            any_fail = True
        print(
            f"[SCORECARD][{lang}] overall={card['overall']} counts={card['counts']} "
            f"-> Workspace/{args.slug}/qa/scorecard_{lang}.json"
        )
    if args.strict and any_fail:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
