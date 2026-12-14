import asyncio
import json
import subprocess
from pathlib import Path

import edge_tts

VOICE = "en-US-AndrewNeural"
RATE = "+5%"
TEXT = (
    "If you hide from a Category 5 hurricane inside a steel shipping container, you think you're safe. "
    "But 165 miles per hour winds turn a hollow steel box into a giant sail, flipping it across the yard. "
    "So you bolt steel straps into deep concrete piers and bury the floor. That's wind anchoring. "
    "Then storm surge floods the ground—so you weld waterproof hatches, add a snorkel vent, and stock supplies inside. "
    "Now you survive the hurricane easily... until the storm passes and someone stacks another container on top."
)

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "voice"
OUT_DIR.mkdir(parents=True, exist_ok=True)
MP3_PATH = OUT_DIR / "voice_raw.mp3"
WAV_PATH = OUT_DIR / "voice.wav"
WORDS_PATH = OUT_DIR / "words.json"


async def synth():
    comm = edge_tts.Communicate(TEXT, VOICE, rate=RATE, boundary="WordBoundary")
    words = []
    audio_chunks = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            start_ms = round(chunk["offset"] / 10000.0, 2)
            dur_ms = round(chunk["duration"] / 10000.0, 2)
            words.append({
                "id": f"w{len(words)}",
                "text": chunk["text"],
                "start_ms": start_ms,
                "end_ms": round(start_ms + dur_ms, 2),
                "start": round(start_ms / 1000.0, 4),
                "end": round((start_ms + dur_ms) / 1000.0, 4),
            })
    MP3_PATH.write_bytes(bytes(audio_chunks))
    return words


def main():
    words = asyncio.run(synth())
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(MP3_PATH), "-ac", "1", "-ar", "48000", str(WAV_PATH)
    ], check=True)
    probe = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(WAV_PATH)
    ], capture_output=True, text=True, check=True)
    dur = float(probe.stdout.strip())
    payload = {
        "voice": VOICE,
        "rate": RATE,
        "duration_s": round(dur, 3),
        "word_count": len(words),
        "words": words,
    }
    WORDS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Synthesized {len(words)} words, duration={dur:.3f}s -> {WAV_PATH}")
    for w in words:
        print(f"{w['id']:>3s} {w['start']:7.3f}-{w['end']:7.3f} {w['text']}")


if __name__ == "__main__":
    main()
