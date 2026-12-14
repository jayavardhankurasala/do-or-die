"""Shared Edge TTS synthesis and SentenceBoundary-proportional word timing helpers."""

import asyncio
import re
from pathlib import Path

import edge_tts


async def synth_with_boundary(text: str, voice: str, boundary: str, out_mp3: Path | None = None):
    """Synthesize speech + capture boundary events from a single audio stream."""
    last_err = None
    for _ in range(3):
        try:
            comm = edge_tts.Communicate(text, voice, rate="+5%", boundary=boundary)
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
