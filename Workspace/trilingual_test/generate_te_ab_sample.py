#!/usr/bin/env python3
"""Generate an upgraded ~15s Telugu A/B audio/video sample (WP14) at broadcast spec."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

import ffmpeg_master  # noqa: E402
from lib.audio_utils import SR, assert_broadcast_master  # noqa: E402
from lib.paths import TMP_DIR, configure_temp_env  # noqa: E402
from lib.tts import (  # noqa: E402
    TIGHTENED_TE_SHORTS_SAMPLE,
    get_tts_profile,
    proportional_words_from_sentences,
    synth_with_boundary,
    tighten_indic_clauses,
    trim_inter_sentence_dead_air,
)

OUT_DIR = Path(__file__).resolve().parent


async def build_te_sample() -> dict:
    configure_temp_env()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    profile = get_tts_profile("te")
    text = tighten_indic_clauses(TIGHTENED_TE_SHORTS_SAMPLE, "te")

    raw_mp3 = OUT_DIR / "te_upgraded_raw.mp3"
    vo_wav = OUT_DIR / "te_upgraded_vo.wav"
    mix_pre = OUT_DIR / "te_upgraded_mix_pre.wav"
    master_wav = OUT_DIR / "te_upgraded_sample.wav"
    master_mp4 = OUT_DIR / "te_upgraded_sample.mp4"
    meta_json = OUT_DIR / "te_upgraded_sample.json"

    word_events, sent_events, audio_bytes = await synth_with_boundary(
        text, profile["voice"], "SentenceBoundary", raw_mp3, rate=profile["rate"]
    )
    if not audio_bytes:
        raise RuntimeError("Empty Telugu synthesis output")

    ffmpeg_master.process_vo(raw_mp3, vo_wav)
    vo_samples, sr = sf.read(str(vo_wav), dtype="float32", always_2d=False)
    dur_ms = (len(vo_samples) / sr) * 1000.0
    words = proportional_words_from_sentences(text, sent_events or word_events, dur_ms)

    # Trim dead air >160ms between sentences & shift timestamps cleanly
    trimmed, shifted_words, trim_stats = trim_inter_sentence_dead_air(
        np.asarray(vo_samples, dtype=np.float32),
        int(sr),
        words,
        max_pause_ms=float(profile["max_pause_ms"]),
    )
    sf.write(str(vo_wav), trimmed, int(sr), subtype="PCM_16")

    # Add subtle -28 dB deep-ocean warmth bed so A/B listening matches broadcast Shorts density
    n_samples = len(trimmed)
    t = np.arange(n_samples, dtype=np.float32) / SR
    sub = 0.018 * np.sin(2.0 * np.pi * 68.0 * t) + 0.008 * np.sin(2.0 * np.pi * 136.0 * t)
    rng = np.random.default_rng(14)
    bed_l = np.convolve(rng.normal(0.0, 0.006, n_samples).astype(np.float32), np.ones(24, dtype=np.float32) / 24.0, mode="same") + sub
    bed_r = np.roll(bed_l, 480)
    stereo_vo = np.column_stack([trimmed, trimmed]) if trimmed.ndim == 1 else trimmed
    pre_mix = np.clip(stereo_vo + np.column_stack([bed_l, bed_r]), -0.95, 0.95).astype(np.float32)
    sf.write(str(mix_pre), pre_mix, SR, subtype="PCM_16")

    ln_stats = ffmpeg_master.master_two_pass(mix_pre, master_wav, target_i=-14.2, target_tp=-1.6, target_lra=5.0)
    wav_stats = ffmpeg_master.measure_media(master_wav)
    assert_broadcast_master(wav_stats)

    # Mux with a clean 1080x1920 title slate so the MP4 plays in any phone/browser player
    dur_s = len(pre_mix) / SR
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=#06130c:s=1080x1920:r=30:d={dur_s:.3f}",
        "-i",
        str(master_wav),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        "-shortest",
        str(master_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    mp4_stats = ffmpeg_master.measure_media(master_mp4)
    assert_broadcast_master(mp4_stats)

    for tmp_f in (raw_mp3, vo_wav, mix_pre):
        if tmp_f.exists():
            tmp_f.unlink()

    report = {
        "voice": profile["voice"],
        "rate": profile["rate"],
        "duration_s": round(dur_s, 3),
        "word_count": len(shifted_words),
        "trim_stats": trim_stats,
        "wav_stats": wav_stats,
        "mp4_stats": mp4_stats,
        "loudnorm": ln_stats,
    }
    meta_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    out = asyncio.run(build_te_sample())
    print(json.dumps(out, indent=2, ensure_ascii=False))
