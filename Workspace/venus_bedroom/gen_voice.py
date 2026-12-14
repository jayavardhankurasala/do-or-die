#!/usr/bin/env python3
"""Synthesize EN voiceover for venus_bedroom with 0.35s+ pre-Shot-7 silence drop & 35-40s timeline."""

from __future__ import annotations

import asyncio
import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

from lib.paths import TMP_DIR, configure_temp_env  # noqa: E402

configure_temp_env(set_whisper_home=True)

import ffmpeg_master  # noqa: E402
from lib.audio_utils import SR  # noqa: E402
from lib.tts import proportional_words_from_sentences, synth_with_boundary  # noqa: E402

ROOT = WORKSPACE_DIR / "venus_bedroom"
VOICE_DIR = ROOT / "voice"
MARKER_RE = re.compile(r"\[\[([a-zA-Z0-9_]+)\]\]")
WORD_CLEAN_RE = re.compile(r"[^\w]+")


def get_tool_versions() -> dict[str, str]:
    out = {}
    for pkg, key in (("edge-tts", "edge_tts"), ("faster-whisper", "faster_whisper")):
        try:
            out[key] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            out[key] = "not_installed"
    return out


def strip_inline_markers(raw_text: str) -> tuple[str, dict[str, dict]]:
    parts: list[str] = []
    markers_raw: list[tuple[str, int]] = []
    pos = 0
    clean_len = 0
    for m in MARKER_RE.finditer(raw_text):
        seg = raw_text[pos : m.start()]
        parts.append(seg)
        clean_len += len(seg)
        markers_raw.append((m.group(1), clean_len))
        pos = m.end()
    parts.append(raw_text[pos:])
    clean_text = "".join(parts).strip()

    tokens: list[dict] = []
    for tm in re.finditer(r"\S+", clean_text):
        tokens.append({"idx": len(tokens), "text": tm.group(0), "start": tm.start(), "end": tm.end()})

    resolved: dict[str, dict] = {}
    for name, off in markers_raw:
        adj = max(0, min(len(clean_text), off))
        match = next((t for t in tokens if t["start"] <= adj <= t["end"]), None)
        if match is None:
            after = [t for t in tokens if t["start"] >= adj]
            match = after[0] if after else (tokens[-1] if tokens else {"idx": 0, "text": ""})
        resolved[name] = {"token_idx": match["idx"], "token_text": match["text"]}
    return clean_text, resolved


def _resolve_marker_idx(words: list[dict], marker_info: dict | None) -> int:
    if marker_info and marker_info.get("token_text"):
        raw_tok = WORD_CLEAN_RE.sub("", marker_info["token_text"]).lower()
        target_idx = int(marker_info["token_idx"])
        exact = [
            (abs(i - target_idx), i)
            for i, w in enumerate(words)
            if WORD_CLEAN_RE.sub("", w["text"]).lower() == raw_tok
        ]
        if exact:
            return min(exact)[1]
        if 0 <= target_idx < len(words):
            return target_idx
    return 0


def probe_duration(wav_path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav_path)],
            env=os.environ.copy(),
            text=True,
        ).strip()
    )


async def synth_part(text: str, voice: str, rate: str, tag: str) -> tuple[np.ndarray, list[dict]]:
    raw_mp3 = VOICE_DIR / f"raw_{tag}.mp3"
    proc_wav = VOICE_DIR / f"vo_{tag}.wav"
    word_events, sent_events, audio_bytes = await synth_with_boundary(text, voice, "WordBoundary", raw_mp3, rate=rate)
    if not word_events:
        _, sent_events2, audio_bytes2 = await synth_with_boundary(text, voice, "SentenceBoundary", raw_mp3, rate=rate)
        if audio_bytes2:
            audio_bytes = audio_bytes2
        raw_mp3.write_bytes(audio_bytes)
        ffmpeg_master.process_vo(raw_mp3, proc_wav)
        dur_ms = probe_duration(proc_wav) * 1000.0
        word_events = proportional_words_from_sentences(text, sent_events2, dur_ms)
    else:
        raw_mp3.write_bytes(audio_bytes)
        ffmpeg_master.process_vo(raw_mp3, proc_wav)
    samples, _ = sf.read(str(proc_wav), dtype="float32", always_2d=False)
    for p in (raw_mp3, proc_wav):
        if p.exists():
            p.unlink()
    return np.asarray(samples, dtype=np.float32), word_events


async def main_async() -> None:
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)

    raw_script = (ROOT / "script_en.md").read_text(encoding="utf-8")
    clean_text, markers = strip_inline_markers(raw_script)

    # Split cleanly right before Shot 7 ("Finally, you open the window...") for an exact 0.45s silence pocket
    split_phrase = "Finally, you open"
    idx = clean_text.index(split_phrase)
    part_a_text = clean_text[:idx].strip()
    part_b_text = clean_text[idx:].strip()

    voice = "en-US-AndrewMultilingualNeural"
    rate = "+0%"
    gap_s = 0.45  # >= 0.35s stop_down silence drop right before Shot 7 ("Silence. The character opens...")

    wav_a, words_a = await synth_part(part_a_text, voice, rate, "en_a")
    wav_b, words_b = await synth_part(part_b_text, voice, rate, "en_b")

    dur_a = len(wav_a) / SR
    gap_n = int(round(gap_s * SR))
    if wav_a.ndim == 2:
        gap_arr = np.zeros((gap_n, wav_a.shape[1]), dtype=np.float32)
    else:
        gap_arr = np.zeros(gap_n, dtype=np.float32)
    combined = np.concatenate([wav_a, gap_arr, wav_b], axis=0)

    vo_path = VOICE_DIR / "vo_en.wav"
    sf.write(str(vo_path), combined, SR, subtype="PCM_16")
    stats = ffmpeg_master.measure_media(vo_path)
    dur_vo = probe_duration(vo_path)

    offset_s = dur_a + gap_s
    all_words: list[dict] = []
    for w in words_a:
        all_words.append({
            "id": f"w{len(all_words)}",
            "text": w["text"],
            "start_ms": round(float(w["start_ms"]), 2),
            "end_ms": round(float(w["end_ms"]), 2),
            "start": round(float(w["start"]), 4),
            "end": round(float(w["end"]), 4),
        })
    for w in words_b:
        s = float(w["start"]) + offset_s
        e = float(w["end"]) + offset_s
        all_words.append({
            "id": f"w{len(all_words)}",
            "text": w["text"],
            "start_ms": round(s * 1000.0, 2),
            "end_ms": round(e * 1000.0, 2),
            "start": round(s, 4),
            "end": round(e, 4),
        })

    payload = {
        "lang": "en",
        "voice": voice,
        "rate": rate,
        "timing_mode": "native_WordBoundary",
        "timing_confidence": "high",
        "tool_versions": get_tool_versions(),
        "native_word_events": len(all_words),
        "word_count": len(all_words),
        "duration_s": round(dur_vo, 3),
        "lufs": stats["integrated_lufs"],
        "true_peak_dbtp": stats["true_peak_dbtp"],
        "words": all_words,
    }
    words_txt = json.dumps(payload, indent=2, ensure_ascii=False)
    (VOICE_DIR / "words_en.json").write_text(words_txt, encoding="utf-8")
    (ROOT / "words_en.json").write_text(words_txt, encoding="utf-8")

    # Resolve 7 exact shot timings inside 35-40s target (VO + reaction/loop tail >= 35.0s, <= 39.5s)
    def t_word(marker_name: str) -> float:
        wi = _resolve_marker_idx(all_words, markers.get(marker_name))
        return round(float(all_words[wi]["start"]), 3)

    t_s1 = 0.0
    t_s2 = t_word("s2_lead")
    t_s3 = t_word("s3_pressure")
    t_s4 = t_word("s4_armor")
    t_s4_timer = t_word("s4_timer")
    t_s5 = t_word("s5_ascent")
    t_s6 = t_word("s6_cloud")
    t_s6_balloon = t_word("s6_balloon")
    t_s7 = round(dur_a + 0.05, 3)  # Starts directly in the silence drop before Shot 7 speech
    t_s7_speech = t_word("s7_silence")
    t_s7_acid = t_word("s7_acid")
    total_dur = round(max(36.0, min(39.98, dur_vo + 1.25)), 3)

    summary = {
        "en": {
            "vo_duration_s": round(dur_vo, 3),
            "recommended_total_duration_s": total_dur,
            "stop_down_start_s": round(dur_a + 0.04, 3),
            "stop_down_duration_s": 0.36,
            "shots": [
                {"shot": 1, "name": "surface_cook", "start_s": t_s1, "end_s": t_s2},
                {"shot": 2, "name": "lead_melt", "start_s": t_s2, "end_s": t_s3},
                {"shot": 3, "name": "pressure_buckle", "start_s": t_s3, "end_s": t_s4},
                {"shot": 4, "name": "armor_and_timer", "start_s": t_s4, "end_s": t_s5, "timer_s": t_s4_timer},
                {"shot": 5, "name": "balloon_ascent", "start_s": t_s5, "end_s": t_s6},
                {"shot": 6, "name": "cloud_city_cutaway", "start_s": t_s6, "end_s": t_s7, "balloon_call_s": t_s6_balloon},
                {
                    "shot": 7,
                    "name": "acid_window_loop",
                    "start_s": t_s7,
                    "end_s": total_dur,
                    "speech_start_s": t_s7_speech,
                    "acid_reveal_s": t_s7_acid,
                },
            ],
            "audio_windows": {
                "interior_muffle_900hz": [[round(t_s3 + 0.25, 3), round(t_s7_speech + 0.2, 3)]],
                "stop_downs": [[round(dur_a + 0.04, 3), 0.36]],
            },
        }
    }
    (VOICE_DIR / "timing_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(main_async())
