"""Shared Trilingual TTS profiles, Edge TTS streaming helpers, and dead-air silence trimmer (WP14)."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

import edge_tts
import numpy as np

DEFAULT_TTS_PROFILES: dict[str, dict[str, Any]] = {
    "en": {
        "voice": "en-US-AndrewMultilingualNeural",
        "rate": "+5%",
        "max_pause_ms": 160.0,
    },
    "hi": {
        "voice": "hi-IN-MadhurNeural",
        "alt_voice": "hi-IN-SwaraNeural",
        "rate": "+9%",
        "max_pause_ms": 160.0,
    },
    "te": {
        "voice": "te-IN-MohanNeural",
        "alt_voice": "te-IN-ShrutiNeural",
        "rate": "+14%",
        "max_pause_ms": 160.0,
    },
}

# Pre-tuned concise Telugu & Hindi A/B script variants with shorter punchy clauses.
TIGHTENED_TE_SHORTS_SAMPLE = (
    "మరియానా ట్రెంచ్ అడుగున మీ బెడ్‌రూమ్ పెడితే, ఒక్క మిల్లీసెకనులో నలిగిపోతుంది. "
    "ఫ్లాట్ గోడలు పదహారు వేల పీఎస్ఐ ప్రెషర్ తట్టుకోలేవు. "
    "అందుకే గదిని టైటానియం గోళంగా మారుస్తాం—దీన్నే బాతిస్పియర్ అంటారు. "
    "కానీ ఆరు గంటల్లో ఆక్సిజన్ ఖాళీ అవుతుంది. "
    "ఫ్లోర్ కింద ఆక్సిజన్ ట్యాంకులు పెడితే, లైఫ్ సపోర్ట్ రెడీ!"
)

TIGHTENED_HI_SHORTS_SAMPLE = (
    "मरियाना ट्रेंच के तल पर आपका बेडरूम एक मिलीसेकंड में चपटा हो जाएगा। "
    "सीधी दीवारें सोलह हज़ार पीएसआई दबाव नहीं झेल सकतीं। "
    "तो कमरे को टाइटेनियम गोले में बदलते हैं—यही है बाथिस्फीयर। "
    "मगर छह घंटे में ऑक्सीजन खत्म। "
    "फर्श के नीचे ऑक्सीजन टैंक लगाते ही लाइफ सपोर्ट तैयार!"
)


def get_tts_profile(
    lang: str,
    *,
    voice_override: str | None = None,
    rate_override: str | None = None,
) -> dict[str, Any]:
    """Return a copy of the calibrated TTS profile for a language."""
    base = dict(DEFAULT_TTS_PROFILES.get(lang, DEFAULT_TTS_PROFILES["en"]))
    if voice_override:
        base["voice"] = voice_override
    if rate_override:
        base["rate"] = rate_override
    return base


def tighten_indic_clauses(text: str, lang: str) -> str:
    """Normalize punctuation/pauses in Indic scripts for brisk Shorts pacing."""
    cleaned = re.sub(r"\s+", " ", text).strip()
    if lang in ("te", "hi"):
        # Replace long em-dash / ellipsis pauses with crisp comma/period breaks
        cleaned = cleaned.replace("—", ", ").replace("...", ".")
        cleaned = re.sub(r"\s*,\s*", ", ", cleaned)
        cleaned = re.sub(r"\s*\.\s*", ". ", cleaned)
        cleaned = re.sub(r"\s*।\s*", "। ", cleaned)
    return cleaned.strip()


async def synth_with_boundary(
    text: str,
    voice: str,
    boundary: str,
    out_mp3: Path | None = None,
    rate: str = "+5%",
) -> tuple[list[dict], list[dict], bytes]:
    """Synthesize speech + capture boundary events from a single audio stream."""
    last_err: Exception | None = None
    for _ in range(3):
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate, boundary=boundary)
            audio = bytearray()
            word_events = []
            sent_events = []
            async for chunk in comm.stream():
                ctype = chunk["type"]
                if ctype == "audio":
                    audio.extend(chunk["data"])
                elif ctype == "WordBoundary":
                    s_ms = round(chunk["offset"] / 10000.0, 2)
                    d_ms = round(chunk["duration"] / 10000.0, 2)
                    word_events.append({
                        "text": chunk["text"],
                        "start_ms": s_ms,
                        "end_ms": round(s_ms + d_ms, 2),
                        "start": round(s_ms / 1000.0, 4),
                        "end": round((s_ms + d_ms) / 1000.0, 4),
                    })
                elif ctype == "SentenceBoundary":
                    s_ms = round(chunk["offset"] / 10000.0, 2)
                    d_ms = round(chunk["duration"] / 10000.0, 2)
                    sent_events.append({
                        "text": chunk["text"],
                        "start_ms": s_ms,
                        "end_ms": round(s_ms + d_ms, 2),
                    })
            audio_bytes = bytes(audio)
            if out_mp3 is not None:
                out_mp3.write_bytes(audio_bytes)
            return word_events, sent_events, audio_bytes
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8)
    assert last_err is not None
    raise last_err


def proportional_words_from_sentences(full_text: str, sent_events: list[dict], dur_ms: float) -> list[dict]:
    """Distribute word timestamps proportionally within SentenceBoundary spans (Indic/Unicode safe)."""
    spans = sent_events if sent_events else [{"text": full_text, "start_ms": 40.0, "end_ms": max(120.0, dur_ms - 40.0)}]
    words = []
    for sp in spans:
        tokens = [tok for tok in sp["text"].split() if tok]
        if not tokens:
            tokens = [tok for tok in full_text.split() if tok]
        weights = [max(1, len(re.sub(r"[^\w\u0900-\u097F\u0C00-\u0C7F]", "", tok))) for tok in tokens]
        total_w = float(sum(weights))
        s0 = float(sp["start_ms"])
        s1 = float(sp["end_ms"])
        span_ms = max(100.0, s1 - s0)
        cur = s0
        for tok, w in zip(tokens, weights):
            w_ms = span_ms * (w / total_w)
            words.append({
                "id": f"w{len(words)}",
                "text": tok,
                "start_ms": round(cur, 2),
                "end_ms": round(cur + w_ms, 2),
                "start": round(cur / 1000.0, 4),
                "end": round((cur + w_ms) / 1000.0, 4),
            })
            cur += w_ms
    return words


def trim_inter_sentence_dead_air(
    samples: np.ndarray,
    sr: int,
    words: list[dict],
    *,
    max_pause_ms: float = 160.0,
    protected_windows_s: list[tuple[float, float]] | None = None,
    silence_db: float = -42.0,
    frame_ms: float = 10.0,
) -> tuple[np.ndarray, list[dict], dict[str, Any]]:
    """Cap interior silent dead-air gaps at `max_pause_ms`, keeping protected windows and shifting word timings.

    Args:
        samples: Mono `(N,)` or multi-channel `(N, C)` float audio array.
        sr: Sample rate in Hz.
        words: Word timing dicts containing `start`, `end`, `start_ms`, `end_ms`.
        max_pause_ms: Maximum silent pause allowed between utterances.
        protected_windows_s: List of `(start_s, end_s)` intervals (e.g. intentional 0.35s stop_downs)
            that must never be shortened.
        silence_db: Energy threshold below which frames are considered silent.
        frame_ms: Analysis window size in milliseconds.

    Returns:
        `(trimmed_samples, shifted_words, stats)`
    """
    arr = np.asarray(samples, dtype=np.float32)
    is_1d = arr.ndim == 1
    work = arr[:, None] if is_1d else arr
    n_samples = work.shape[0]
    if n_samples == 0:
        return arr.copy(), [dict(w) for w in words], {"trimmed_ms": 0.0, "cuts": [], "max_pause_ms": max_pause_ms}

    hop = max(1, int(round(sr * frame_ms / 1000.0)))
    n_frames = n_samples // hop
    if n_frames == 0:
        return arr.copy(), [dict(w) for w in words], {"trimmed_ms": 0.0, "cuts": [], "max_pause_ms": max_pause_ms}

    mono = np.mean(np.abs(work[: n_frames * hop]), axis=1)
    # Use RMS over frames
    frames = np.mean(np.square(work[: n_frames * hop]), axis=1).reshape(n_frames, hop)
    rms = np.sqrt(np.mean(frames, axis=1) + 1e-24)
    rms_db = 20.0 * np.log10(rms)
    is_silent = rms_db < silence_db
    del mono

    # Identify first & last active frames so leading/trailing silence isn't cut accidentally
    active_idx = np.flatnonzero(~is_silent)
    if len(active_idx) == 0:
        return arr.copy(), [dict(w) for w in words], {"trimmed_ms": 0.0, "cuts": [], "max_pause_ms": max_pause_ms}
    first_active = int(active_idx[0])
    last_active = int(active_idx[-1])

    max_pause_samp = int(round(sr * max_pause_ms / 1000.0))
    protected = protected_windows_s or []

    # Collect contiguous silent runs strictly inside [first_active, last_active]
    raw_runs: list[tuple[int, int]] = []
    idx = first_active
    while idx <= last_active:
        if is_silent[idx]:
            end = idx + 1
            while end <= last_active and is_silent[end]:
                end += 1
            s_samp = idx * hop
            e_samp = min(n_samples, end * hop)
            if e_samp - s_samp > max_pause_samp:
                raw_runs.append((s_samp, e_samp))
            idx = end
        else:
            idx += 1

    # Filter against protected windows and clamp cuts away from spoken words
    word_spans_samp = [
        (int(round(float(w["start"]) * sr)), int(round(float(w["end"]) * sr)))
        for w in words
        if "start" in w and "end" in w
    ]

    keep_half = max_pause_samp // 2
    cuts_samp: list[tuple[int, int]] = []
    for run_s, run_e in raw_runs:
        cut_s = run_s + keep_half
        cut_e = run_e - (max_pause_samp - keep_half)
        if cut_e <= cut_s:
            continue
        cut_s_sec = cut_s / sr
        cut_e_sec = cut_e / sr
        if any(not (cut_e_sec <= p0 or cut_s_sec >= p1) for p0, p1 in protected):
            continue
        # Never slice into a labeled word span
        if any(not (cut_e <= ws or cut_s >= we) for ws, we in word_spans_samp):
            continue
        cuts_samp.append((cut_s, cut_e))

    if not cuts_samp:
        return arr.copy(), [dict(w) for w in words], {"trimmed_ms": 0.0, "cuts": [], "max_pause_ms": max_pause_ms}

    # Build output slices with short 5ms fade around each splice to avoid clicks
    fade_n = min(int(round(sr * 0.005)), keep_half // 2)
    pieces: list[np.ndarray] = []
    cursor = 0
    cuts_meta: list[dict[str, float]] = []
    for cut_s, cut_e in cuts_samp:
        seg = work[cursor:cut_s].copy()
        if fade_n > 1 and seg.shape[0] > fade_n:
            seg[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)[:, None]
        pieces.append(seg)
        cuts_meta.append({
            "orig_cut_start_s": round(cut_s / sr, 4),
            "orig_cut_end_s": round(cut_e / sr, 4),
            "removed_ms": round((cut_e - cut_s) * 1000.0 / sr, 2),
        })
        cursor = cut_e
        if fade_n > 1 and cursor + fade_n < n_samples:
            # Mark next slice head to fade in by wrapping a tiny head envelope
            pass
    tail = work[cursor:].copy()
    pieces.append(tail)

    # Apply symmetric head fade-in on pieces immediately following a cut
    for i in range(1, len(pieces)):
        if fade_n > 1 and pieces[i].shape[0] > fade_n:
            pieces[i][:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)[:, None]

    out_work = np.concatenate(pieces, axis=0)
    out = out_work[:, 0] if is_1d else out_work

    # Shift word timestamps by exact cumulative removed milliseconds strictly preceding each word boundary
    shifted_words: list[dict] = []
    for w in words:
        nw = dict(w)
        orig_s_ms = float(nw.get("start_ms", float(nw.get("start", 0.0)) * 1000.0))
        orig_e_ms = float(nw.get("end_ms", float(nw.get("end", 0.0)) * 1000.0))
        shift_s_ms = sum(
            c["removed_ms"] for c in cuts_meta if orig_s_ms >= c["orig_cut_end_s"] * 1000.0 - 0.5
        )
        shift_e_ms = sum(
            c["removed_ms"] for c in cuts_meta if orig_e_ms >= c["orig_cut_end_s"] * 1000.0 - 0.5
        )
        new_s_ms = max(0.0, round(orig_s_ms - shift_s_ms, 2))
        new_e_ms = max(new_s_ms, round(orig_e_ms - shift_e_ms, 2))
        nw["start_ms"] = new_s_ms
        nw["end_ms"] = new_e_ms
        nw["start"] = round(new_s_ms / 1000.0, 4)
        nw["end"] = round(new_e_ms / 1000.0, 4)
        shifted_words.append(nw)

    total_removed_ms = round(sum(c["removed_ms"] for c in cuts_meta), 2)
    return out, shifted_words, {
        "trimmed_ms": total_removed_ms,
        "cuts": cuts_meta,
        "max_pause_ms": max_pause_ms,
    }
