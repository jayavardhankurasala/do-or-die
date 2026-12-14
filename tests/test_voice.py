"""Unit tests for WP4 inline markers, timing_summary reproducibility, and same-stream TTS fallback."""

import asyncio
import json
import sys
from pathlib import Path

MB_DIR = Path(__file__).resolve().parent.parent / "Workspace" / "mariana_bedroom"
if str(MB_DIR) not in sys.path:
    sys.path.insert(0, str(MB_DIR))

import gen_voice  # noqa: E402


def test_script_files_match_and_timing_summary_identical():
    stored = json.loads((MB_DIR / "voice" / "timing_summary.json").read_text(encoding="utf-8"))
    recomputed = gen_voice.build_timing_summary(write=False)
    assert recomputed == stored


def test_indic_fallback_uses_same_stream_and_prefers_sentence_boundary(tmp_path: Path, monkeypatch):
    voice_dir = tmp_path / "voice"
    root_dir = tmp_path / "ep"
    voice_dir.mkdir(parents=True)
    root_dir.mkdir(parents=True)
    monkeypatch.setattr(gen_voice, "VOICE_DIR", voice_dir)
    monkeypatch.setattr(gen_voice, "ROOT", root_dir)
    monkeypatch.setattr(gen_voice, "TMP_DIR", tmp_path / "tmp")

    async def fake_synth(text: str, voice: str, boundary: str, out_mp3=None):
        if boundary == "WordBoundary":
            return [], [], b"STREAM_ONE_EMPTY_WB"
        return [], [{"text": text, "start_ms": 50.0, "end_ms": 1950.0}], b"STREAM_TWO_SENTENCE"

    def fake_process_vo(in_mp3: Path, out_wav: Path):
        # Verify wav comes from the SentenceBoundary stream bytes, not stream 1!
        assert in_mp3.read_bytes() == b"STREAM_TWO_SENTENCE"
        out_wav.write_bytes(b"RIFF_PROCESSED_FROM_STREAM_TWO")
        return out_wav

    monkeypatch.setattr(gen_voice, "synth_with_boundary", fake_synth)
    monkeypatch.setattr(gen_voice.ffmpeg_master, "process_vo", fake_process_vo)
    monkeypatch.setattr(gen_voice, "probe_duration", lambda p: 2.0)
    monkeypatch.setattr(
        gen_voice.ffmpeg_master,
        "measure_media",
        lambda p: {"integrated_lufs": -19.2, "true_peak_dbtp": -6.0, "lra_lu": 2.0},
    )
    monkeypatch.setattr(
        gen_voice,
        "whisper_word_timestamps",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("whisper tiny must not run before SentenceBoundary for hi/te")),
    )

    payload = asyncio.run(
        gen_voice.synthesize_case({"lang": "hi", "voice": "hi-IN-MadhurNeural", "text": "दो शब्द परीक्षण।"})
    )
    assert payload["timing_mode"] == "proportional_SentenceBoundary_fallback"
    assert payload["timing_confidence"] == "medium"
    assert "edge_tts" in payload["tool_versions"]
    assert "faster_whisper" in payload["tool_versions"]
    assert (voice_dir / "raw_hi.mp3").read_bytes() == b"STREAM_TWO_SENTENCE"


def test_proportional_words_from_sentences_invariants():
    spans = [
        {"text": "Hello Mariana!", "start_ms": 100.0, "end_ms": 1100.0},
        {"text": "दो शब्द", "start_ms": 1200.0, "end_ms": 2200.0},
    ]
    words = gen_voice.proportional_words_from_sentences("Hello Mariana! दो शब्द", spans, 2500.0)
    assert len(words) == 4
    assert words[0]["start_ms"] == 100.0
    assert words[-1]["end_ms"] == 2200.0
    for i in range(len(words) - 1):
        assert words[i]["end_ms"] <= words[i + 1]["start_ms"] + 0.05

    # Empty sent_events fallback across total dur_ms
    fb = gen_voice.proportional_words_from_sentences("one two three", [], 3000.0)
    assert len(fb) == 3
    assert fb[0]["start"] < fb[0]["end"] <= fb[-1]["end"]


def test_trim_inter_sentence_dead_air_shifts_timestamps_and_respects_stop_down():
    import numpy as np
    from lib.tts import (
        DEFAULT_TTS_PROFILES,
        get_tts_profile,
        tighten_indic_clauses,
        trim_inter_sentence_dead_air,
    )

    sr = 48000
    # 0.0-0.5s tone1, 0.5-1.2s silence (700ms gap), 1.2-1.7s tone2, 1.7-2.2s protected stop_down (500ms), 2.2-2.7s tone3
    n_total = int(2.7 * sr)
    sig = np.zeros(n_total, dtype=np.float32)
    t1 = np.arange(int(0.5 * sr)) / sr
    sig[0 : int(0.5 * sr)] = 0.2 * np.sin(2 * np.pi * 440.0 * t1)
    sig[int(1.2 * sr) : int(1.7 * sr)] = 0.2 * np.sin(2 * np.pi * 520.0 * t1)
    sig[int(2.2 * sr) : int(2.7 * sr)] = 0.2 * np.sin(2 * np.pi * 660.0 * t1)

    words = [
        {"id": "w0", "text": "one", "start": 0.0, "end": 0.5, "start_ms": 0.0, "end_ms": 500.0},
        {"id": "w1", "text": "two", "start": 1.2, "end": 1.7, "start_ms": 1200.0, "end_ms": 1700.0},
        {"id": "w2", "text": "three", "start": 2.2, "end": 2.7, "start_ms": 2200.0, "end_ms": 2700.0},
    ]

    trimmed, shifted, stats = trim_inter_sentence_dead_air(
        sig,
        sr,
        words,
        max_pause_ms=160.0,
        protected_windows_s=[(1.7, 2.2)],
    )
    # 700ms gap trimmed down to ~160ms => ~540ms removed, protected 500ms gap untouched
    assert 500.0 <= stats["trimmed_ms"] <= 580.0
    assert len(stats["cuts"]) == 1
    assert len(trimmed) < len(sig)
    assert shifted[0]["start_ms"] == 0.0
    assert abs((words[1]["start_ms"] - shifted[1]["start_ms"]) - stats["trimmed_ms"]) < 1.0
    assert abs((words[2]["start_ms"] - shifted[2]["start_ms"]) - stats["trimmed_ms"]) < 1.0
    # Protected gap between w1 end and w2 start remains ~500ms
    assert abs((shifted[2]["start_ms"] - shifted[1]["end_ms"]) - 500.0) < 1.0

    te_prof = get_tts_profile("te")
    assert te_prof["rate"] == "+14%"
    assert DEFAULT_TTS_PROFILES["hi"]["rate"] == "+9%"
    assert "—" not in tighten_indic_clauses("గదిని—మారుస్తాం...", "te")

