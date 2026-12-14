import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import edge_tts
from PIL import Image

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.paths import FONTS_DIR, configure_temp_env, find_headless_chrome  # noqa: E402

ROOT = WORKSPACE_DIR / "trilingual_test"

ENV = configure_temp_env(os.environ.copy())

CASES = [
    {
        "lang": "en",
        "voice": "en-US-AndrewMultilingualNeural",
        "text": "165 miles per hour winds flip a hollow steel box!",
        "caption_sample": "hollow steel box!",
        "font_file": "Montserrat-ExtraBold.ttf",
        "label": "ENGLISH (Style A @ 31.5%)",
    },
    {
        "lang": "hi",
        "voice": "hi-IN-MadhurNeural",
        "text": "165 मील प्रति घंटे की हवाएँ खाली स्टील बॉक्स को पलट देती हैं!",
        "caption_sample": "खाली स्टील बॉक्स",
        "font_file": "NotoSansDevanagari-ExtraBold.ttf",
        "label": "HINDI / DEVANAGARI (Style A @ 31.5%)",
    },
    {
        "lang": "te",
        "voice": "te-IN-MohanNeural",
        "text": "గంటకు 165 మైళ్ల గాలులు ఖాళీ స్టీల్ బాక్స్‌ను పల్టీ కొట్టిస్తాయి!",
        "caption_sample": "ఖాళీ స్టీల్ బాక్స్‌ను",
        "font_file": "NotoSansTelugu-ExtraBold.ttf",
        "label": "TELUGU (Style A @ 31.5%)",
    },
]

VOCAL_CHAIN = (
    "highpass=f=80,"
    "equalizer=f=160:t=q:w=1.2:g=2,"
    "equalizer=f=3500:t=q:w=1.2:g=3,"
    "equalizer=f=10000:t=q:w=1.2:g=1.5,"
    "volume=6dB,"
    "acompressor=threshold=-18dB:ratio=3:attack=5:release=60,"
    "alimiter=limit=0.89"
)


async def synth_with_boundary(text: str, voice: str, boundary: str, out_mp3: Path):
    last_err = None
    for attempt in range(3):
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
            out_mp3.write_bytes(bytes(audio))
            return word_events, sent_events
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8)
    raise last_err


def proportional_words_from_sentences(full_text: str, sent_events: list[dict], dur_ms: float) -> list[dict]:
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


def render_caption_png(case: dict, out_html: Path, out_png: Path):
    font_uri = (FONTS_DIR / case["font_file"]).as_uri()
    html = f"""<!doctype html>
<html lang="{case['lang']}">
<head>
  <meta charset="UTF-8" />
  <style>
    @font-face {{
      font-family: "BroadcastCap";
      src: url("{font_uri}") format("truetype");
      font-weight: 800;
      font-style: normal;
    }}
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    html, body {{
      width: 1080px;
      height: 1920px;
      overflow: hidden;
      background: linear-gradient(180deg, #5d7384 0%, #748b9c 45%, #4a5a42 46%, #3f4b38 100%);
      font-family: "BroadcastCap", sans-serif;
    }}
    .stage {{
      position: relative;
      width: 1080px;
      height: 1920px;
    }}
    .topbar {{
      position: absolute;
      top: 120px;
      left: 72px;
      right: 72px;
      padding: 18px 26px;
      border-radius: 18px;
      background: rgba(11, 10, 12, 0.72);
      border: 3px solid #fbbf24;
      color: #fbbf24;
      font-size: 32px;
      font-weight: 800;
      text-align: center;
      font-family: sans-serif;
    }}
    .guide-line {{
      position: absolute;
      left: 0;
      right: 0;
      bottom: 31.5%;
      border-top: 2px dashed rgba(251, 191, 36, 0.45);
    }}
    .cap-wrap {{
      position: absolute;
      left: 0;
      width: 100%;
      bottom: 31.5%;
      transform: translateY(50%);
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      padding: 0 56px;
    }}
    .cap-text {{
      display: inline-block;
      font-family: "BroadcastCap", sans-serif;
      font-weight: 800;
      font-size: 68px;
      line-height: 1.24;
      color: #ffffff;
      paint-order: stroke fill;
      -webkit-text-stroke: 15px #0b0a0c;
      text-shadow:
        0 6px 0 #0b0a0c,
        0 12px 24px rgba(0, 0, 0, 0.55);
    }}
  </style>
</head>
<body>
  <div class="stage">
    <div class="topbar">{case['label']} — {case['font_file']}</div>
    <div class="guide-line"></div>
    <div class="cap-wrap">
      <div class="cap-text">{case['caption_sample']}</div>
    </div>
  </div>
</body>
</html>
"""
    out_html.write_text(html, encoding="utf-8")
    from lib.paths import TMP_DIR

    prof = TMP_DIR / ("chrome_prof_" + case["lang"])
    prof.mkdir(parents=True, exist_ok=True)
    chrome_exe = find_headless_chrome()
    res = subprocess.run(
        [
            str(chrome_exe),
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--window-size=1080,1920",
            "--hide-scrollbars",
            f"--user-data-dir={prof}",
            f"--screenshot={out_png}",
            out_html.as_uri(),
        ],
        env=ENV,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0 or not out_png.exists():
        raise RuntimeError(f"Chrome screenshot failed for {case['lang']}: {res.stderr}")


def measure_wav(wav_path: Path) -> tuple[float, float, float]:
    dur = float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav_path)],
            env=ENV,
            text=True,
        ).strip()
    )
    eb = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav_path), "-vn", "-af", "ebur128=peak=true", "-f", "null", os.devnull],
        env=ENV,
        capture_output=True,
        text=True,
    )
    m_i = re.search(r"Integrated loudness:\s+I:\s+([-\d.]+)\s+LUFS", eb.stderr)
    m_tp = re.search(r"True peak:\s+Peak:\s+([-\d.]+)\s+dBFS", eb.stderr)
    lufs = float(m_i.group(1)) if m_i else -99.0
    tp = float(m_tp.group(1)) if m_tp else 0.0
    return dur, lufs, tp


async def run_all():
    ROOT.mkdir(parents=True, exist_ok=True)
    summary = []
    for c in CASES:
        lang = c["lang"]
        mp3_path = ROOT / f"raw_{lang}.mp3"
        wav_path = ROOT / f"vo_{lang}.wav"
        words_path = ROOT / f"words_{lang}.json"
        html_path = ROOT / f"cap_{lang}.html"
        png_path = ROOT / f"cap_{lang}.png"

        # 1. Try native WordBoundary first
        word_events, sent_events = await synth_with_boundary(c["text"], c["voice"], "WordBoundary", mp3_path)
        timing_mode = "native_WordBoundary"

        # Convert + process with Bus 1 broadcast vocal EQ/comp/limiter
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mp3_path), "-af", VOCAL_CHAIN, "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(wav_path)
            ],
            env=ENV,
            check=True,
        )
        dur, lufs, tp = measure_wav(wav_path)

        if len(word_events) > 0:
            words = [{"id": f"w{i}", **w} for i, w in enumerate(word_events)]
        else:
            # Automatic fallback: query SentenceBoundary (or total duration) & apportion word timestamps
            _, sent_events2 = await synth_with_boundary(c["text"], c["voice"], "SentenceBoundary", mp3_path)
            timing_mode = "proportional_SentenceBoundary_fallback" if sent_events2 else "proportional_duration_fallback"
            words = proportional_words_from_sentences(c["text"], sent_events2, dur * 1000.0)

        payload = {
            "lang": lang,
            "voice": c["voice"],
            "timing_mode": timing_mode,
            "native_word_events": len(word_events),
            "duration_s": round(dur, 3),
            "lufs": lufs,
            "true_peak_dbtp": tp,
            "words": words,
        }
        words_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        # 2. Render 1080x1920 caption frame PNG with bundled TTF font
        render_caption_png(c, html_path, png_path)
        im = Image.open(png_path)
        sz = im.size
        im.close()

        summary.append({
            "lang": lang,
            "voice": c["voice"],
            "timing_mode": timing_mode,
            "word_count": len(words),
            "duration_s": round(dur, 3),
            "lufs": lufs,
            "true_peak_dbtp": tp,
            "png": str(png_path),
            "png_size": list(sz),
        })

    (ROOT / "smoke_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(run_all())
