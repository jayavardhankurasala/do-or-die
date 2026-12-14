#!/usr/bin/env python3
"""Trilingual voiceover synthesis, Bus 1 vocal processing, word timestamps, and beat timing summary."""

import asyncio
import importlib.metadata
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_WIN_ROOT = Path(r"E:\doordie")
STUDIO_ROOT = (
    Path(os.environ["DOORDIE_ROOT"])
    if os.environ.get("DOORDIE_ROOT")
    else (DEFAULT_WIN_ROOT if DEFAULT_WIN_ROOT.exists() else Path(__file__).resolve().parent.parent.parent)
)
TMP_DIR = STUDIO_ROOT / "remotion-tmp"
os.environ.setdefault("TEMP", str(TMP_DIR))
os.environ.setdefault("TMP", str(TMP_DIR))
os.environ.setdefault("HF_HOME", str(STUDIO_ROOT / "Workspace" / "whisper-cache"))
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

import edge_tts  # noqa: E402

WORKSPACE_DIR = STUDIO_ROOT / "Workspace"
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
import ffmpeg_master  # noqa: E402

ROOT = WORKSPACE_DIR / "mariana_bedroom"
VOICE_DIR = ROOT / "voice"

VOICE_CONFIG = [
    {"lang": "en", "voice": "en-US-AndrewMultilingualNeural", "script": "script_en.md"},
    {"lang": "hi", "voice": "hi-IN-MadhurNeural", "script": "script_hi.md"},
    {"lang": "te", "voice": "te-IN-MohanNeural", "script": "script_te.md"},
]

MARKER_RE = re.compile(r"\[\[([a-zA-Z0-9_]+)\]\]")
WORD_CLEAN_RE = re.compile(r"[^\w\u0900-\u097F\u0C00-\u0C7F]+", flags=re.UNICODE)


def get_tool_versions() -> dict[str, str]:
    """Return installed TTS / ASR package versions recorded into words_<lang>.json."""
    versions = {}
    for pkg, key in (("edge-tts", "edge_tts"), ("faster-whisper", "faster_whisper")):
        try:
            versions[key] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            versions[key] = "not_installed"
    return versions


def strip_inline_markers(raw_text: str) -> tuple[str, dict[str, dict]]:
    """Strip [[marker]] tags before TTS and map each marker to its token index, sentence index, and char offset."""
    clean_parts: list[str] = []
    markers_raw: list[tuple[str, int]] = []
    pos = 0
    clean_len = 0
    for m in MARKER_RE.finditer(raw_text):
        seg = raw_text[pos : m.start()]
        clean_parts.append(seg)
        clean_len += len(seg)
        markers_raw.append((m.group(1), clean_len))
        pos = m.end()
    clean_parts.append(raw_text[pos:])
    clean_text = "".join(clean_parts).strip()

    # Tokenize clean_text into whitespace tokens with char spans + sentence indices
    tokens: list[dict] = []
    sent_idx = 0
    for tm in re.finditer(r"\S+", clean_text):
        tok_str = tm.group(0)
        tokens.append({
            "idx": len(tokens),
            "text": tok_str,
            "start": tm.start(),
            "end": tm.end(),
            "sent_idx": sent_idx,
        })
        if tok_str.endswith((".", "!", "?", "।")):
            sent_idx += 1

    resolved: dict[str, dict] = {}
    for name, char_off in markers_raw:
        # Adjust offset for leading strip if any
        adj = max(0, min(len(clean_text), char_off))
        tok_match = None
        for tok in tokens:
            if tok["start"] <= adj <= tok["end"]:
                tok_match = tok
                break
        if tok_match is None:
            # Find nearest following token or last token before offset
            after = [t for t in tokens if t["start"] >= adj]
            tok_match = after[0] if after else (tokens[-1] if tokens else {"idx": 0, "text": "", "sent_idx": 0})
        resolved[name] = {
            "char_offset": adj,
            "token_idx": tok_match["idx"],
            "sent_idx": tok_match["sent_idx"],
            "token_text": tok_match["text"],
        }
    return clean_text, resolved


def load_script_case(cfg: dict) -> dict:
    """Load script_<lang>.md and parse clean text + inline timing markers."""
    script_path = ROOT / cfg["script"]
    raw = script_path.read_text(encoding="utf-8")
    clean_text, markers = strip_inline_markers(raw)
    return {**cfg, "text": clean_text, "markers": markers}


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


def whisper_word_timestamps(wav_path: Path, language: str = "en", model_size: str = "small") -> list[dict]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(wav_path), language=language, word_timestamps=True)
    words = []
    for seg in segments:
        for w in seg.words or []:
            s_ms = round(w.start * 1000.0, 2)
            e_ms = round(w.end * 1000.0, 2)
            words.append({
                "id": f"w{len(words)}",
                "text": w.word.strip(),
                "start_ms": s_ms,
                "end_ms": e_ms,
                "start": round(w.start, 4),
                "end": round(w.end, 4),
            })
    return words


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


def probe_duration(wav_path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav_path)],
            env=os.environ.copy(),
            text=True,
        ).strip()
    )


async def synthesize_case(c: dict) -> dict:
    """Run TTS synthesis + timing alignment keeping audio bytes and boundary events from the exact same stream."""
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    lang = c["lang"]
    text = c["text"]
    mp3_path = VOICE_DIR / f"raw_{lang}.mp3"
    wav_path = VOICE_DIR / f"vo_{lang}.wav"
    words_voice_path = VOICE_DIR / f"words_{lang}.json"
    words_root_path = ROOT / f"words_{lang}.json"

    word_events, sent_events, audio_bytes = await synth_with_boundary(text, c["voice"], "WordBoundary", None)
    timing_mode = "native_WordBoundary"
    timing_confidence = "high"

    if len(word_events) > 0:
        mp3_path.write_bytes(audio_bytes)
        ffmpeg_master.process_vo(mp3_path, wav_path)
        dur = probe_duration(wav_path)
        stats = ffmpeg_master.measure_media(wav_path)
        words = [{"id": f"w{i}", **w} for i, w in enumerate(word_events)]
    elif lang in ("hi", "te"):
        # For Indic voices without native WordBoundary, prefer SentenceBoundary proportional alignment FIRST on the same stream
        _, sent_events2, audio_bytes2 = await synth_with_boundary(text, c["voice"], "SentenceBoundary", None)
        chosen_bytes = audio_bytes2 if sent_events2 else audio_bytes
        mp3_path.write_bytes(chosen_bytes)
        ffmpeg_master.process_vo(mp3_path, wav_path)
        dur = probe_duration(wav_path)
        stats = ffmpeg_master.measure_media(wav_path)
        if sent_events2:
            timing_mode = "proportional_SentenceBoundary_fallback"
            timing_confidence = "medium"
            words = proportional_words_from_sentences(text, sent_events2, dur * 1000.0)
        else:
            words = []
            try:
                words = whisper_word_timestamps(wav_path, language=lang, model_size="small")
                if words:
                    timing_mode = "faster_whisper_small_int8"
                    timing_confidence = "medium"
            except Exception:
                words = []
            if not words:
                timing_mode = "proportional_duration_fallback"
                timing_confidence = "low"
                words = proportional_words_from_sentences(text, [], dur * 1000.0)
    else:
        # Non-Indic fallback without WordBoundary: re-use SentenceBoundary if needed or forced-lang faster-whisper
        _, sent_events2, audio_bytes2 = await synth_with_boundary(text, c["voice"], "SentenceBoundary", None)
        chosen_bytes = audio_bytes2 if sent_events2 else audio_bytes
        mp3_path.write_bytes(chosen_bytes)
        ffmpeg_master.process_vo(mp3_path, wav_path)
        dur = probe_duration(wav_path)
        stats = ffmpeg_master.measure_media(wav_path)
        words = []
        try:
            words = whisper_word_timestamps(wav_path, language=lang, model_size="small")
            if words:
                timing_mode = "faster_whisper_small_int8"
                timing_confidence = "medium"
        except Exception:
            words = []
        if not words:
            timing_mode = "proportional_SentenceBoundary_fallback" if sent_events2 else "proportional_duration_fallback"
            timing_confidence = "medium" if sent_events2 else "low"
            words = proportional_words_from_sentences(text, sent_events2, dur * 1000.0)

    payload = {
        "lang": lang,
        "voice": c["voice"],
        "rate": "+5%",
        "timing_mode": timing_mode,
        "timing_confidence": timing_confidence,
        "tool_versions": get_tool_versions(),
        "native_word_events": len(word_events),
        "word_count": len(words),
        "duration_s": round(dur, 3),
        "lufs": stats["integrated_lufs"],
        "true_peak_dbtp": stats["true_peak_dbtp"],
        "words": words,
    }
    txt = json.dumps(payload, indent=2, ensure_ascii=False)
    words_voice_path.write_text(txt, encoding="utf-8")
    words_root_path.write_text(txt, encoding="utf-8")
    print(
        f"[{lang}] mode={timing_mode} conf={timing_confidence} words={len(words)} "
        f"dur={dur:.3f}s lufs={stats['integrated_lufs']} tp={stats['true_peak_dbtp']}"
    )
    return payload


async def run_all():
    for cfg in VOICE_CONFIG:
        c = load_script_case(cfg)
        await synthesize_case(c)
    build_timing_summary()


def _find_word_idx(words: list[dict], target: str, start_from: int = 0) -> int:
    t_norm = target.strip().lower()
    for idx in range(start_from, len(words)):
        if words[idx]["text"].strip().lower() == t_norm:
            return idx
    for idx in range(start_from, len(words)):
        if t_norm in words[idx]["text"].strip().lower():
            return idx
    raise ValueError(f"Word {target!r} not found from idx={start_from}")


def _resolve_marker_idx(words: list[dict], marker_info: dict | None, fallback_pair: tuple | None = None) -> int:
    """Resolve an inline script marker against synthesized words, using sentence/token offset or legacy fallback."""
    if marker_info and marker_info.get("token_text"):
        raw_tok = WORD_CLEAN_RE.sub("", marker_info["token_text"]).lower()
        target_idx = int(marker_info["token_idx"])
        max_dist = max(8, len(words) // 8)
        if raw_tok:
            # 1) Prefer exact normalized token matches near expected offset
            exact = [
                (abs(i - target_idx), i)
                for i, w in enumerate(words)
                if WORD_CLEAN_RE.sub("", w["text"]).lower() == raw_tok
            ]
            if exact:
                dist, best_idx = min(exact)
                if dist <= max_dist:
                    return best_idx
            # 2) Substring fallback if compound punctuation split differently
            sub = [
                (abs(i - target_idx), i)
                for i, w in enumerate(words)
                if raw_tok in WORD_CLEAN_RE.sub("", w["text"]).lower()
                or WORD_CLEAN_RE.sub("", w["text"]).lower() in raw_tok
            ]
            if sub:
                dist, best_idx = min(sub)
                if dist <= max_dist:
                    return best_idx
        if 0 <= target_idx < len(words):
            return target_idx
    if fallback_pair:
        return _find_word_idx(words, fallback_pair[0], fallback_pair[1])
    raise ValueError("Unable to resolve timing marker and no fallback provided")


def build_timing_summary(write: bool = True) -> dict:
    legacy_anchors = {
        "en": {
            "b1_end": ("PSI", 0),
            "b2_start": ("So", 20), "b2_end": ("Bathysphere", 25),
            "b3_start": ("Great", 40), "b3_end": ("Support", 55),
            "b4_start": ("Still", 65), "b4_end": ("Harvesting", 90),
            "b5_start": ("Now", 100), "b5_end": ("Earth", 105),
            "b6_start": ("until", 110), "b6_end": ("down", 120),
            "crunch": ("crushes", 10, "flat"),
            "psi_card": ("sixteen", 20, "PSI"),
            "bolt_tanks": ("bolt", 50, "floor"),
            "cable_hook": ("hook", 80, "vent"),
            "phone_popup": ("hungry", 112),
            "bonk_cue": ("down", 120),
        },
        "hi": {
            "b1_end": ("सकतीं", 25),
            "b2_start": ("तो", 30), "b2_end": ("हैं", 46),
            "b3_start": ("बढ़िया", 48), "b3_end": ("सपोर्ट", 70),
            "b4_start": ("फिर", 75), "b4_end": ("हार्वेस्टिंग", 105),
            "b5_start": ("अब", 112), "b5_end": ("है", 120),
            "b6_start": ("बस", 125), "b6_end": ("वाला", 140),
            "crunch": ("चपटा", 15, "देगा"),
            "psi_card": ("सोलह", 22, "प्रेशर"),
            "bolt_tanks": ("फर्श", 58, "हैं"),
            "cable_hook": ("केबल", 98, "जोड़कर"),
            "phone_popup": ("लगी", 130),
            "bonk_cue": ("वाला", 140),
        },
        "te": {
            "b1_end": ("తట్టుకోలేవు", 15),
            "b2_start": ("అందుకే", 18), "b2_end": ("అంటారు", 27),
            "b3_start": ("బాగుంది", 30), "b3_end": ("సపోర్ట్", 47),
            "b4_start": ("అయినా", 50), "b4_end": ("హార్వెస్టింగ్", 72),
            "b5_start": ("ఇప్పుడు", 75), "b5_end": ("మీదే", 80),
            "b6_start": ("కానీ", 82), "b6_end": ("తీసుకురాడు", 92),
            "crunch": ("నలిపేస్తుంది", 9, "నలిపేస్తుంది"),
            "psi_card": ("పదహారు", 13, "ప్రెషర్‌ని"),
            "bolt_tanks": ("ఫ్లోర్", 37, "చేస్తారు"),
            "cable_hook": ("కేబుల్", 66, "వేసి"),
            "phone_popup": ("ఆకలేస్తే", 87),
            "bonk_cue": ("తీసుకురాడు", 92),
        },
    }

    summary = {}
    for cfg in VOICE_CONFIG:
        lang = cfg["lang"]
        a = legacy_anchors[lang]
        case = load_script_case(cfg) if (ROOT / cfg["script"]).exists() else {"markers": {}}
        markers = case.get("markers", {})
        data = json.loads((VOICE_DIR / f"words_{lang}.json").read_text(encoding="utf-8"))
        words = data["words"]
        dur = data["duration_s"]

        def m_idx(key: str, fb: tuple | None = None) -> int:
            return _resolve_marker_idx(words, markers.get(key), fb)

        def w_s(key: str) -> float:
            return words[m_idx(key, a.get(key))]["start"]

        def w_e(key: str) -> float:
            return words[m_idx(key, a.get(key))]["end"]

        b1_s = 0.0
        b1_e = round(w_e("b1_end"), 3)
        b2_s = round(w_s("b2_start"), 3)
        b2_e = round(w_e("b2_end"), 3)
        b3_s = round(w_s("b3_start"), 3)
        b3_e = round(w_e("b3_end"), 3)
        b4_s = round(w_s("b4_start"), 3)
        b4_e = round(w_e("b4_end"), 3)
        b5_s = round(w_s("b5_start"), 3)
        b5_e = round(w_e("b5_end"), 3)
        b6_speech_s = round(w_s("b6_start"), 3)
        b6_speech_e = round(w_e("b6_end"), 3)

        stop_dur = 0.35
        stop_start = round(max(b5_e + 0.05, b6_speech_s - stop_dur - 0.08), 3)
        b6_s = stop_start
        total_dur = round(max(dur, b6_speech_e + 0.65), 3)

        crunch_i0 = m_idx("crunch_start", (a["crunch"][0], a["crunch"][1]))
        crunch_i1 = m_idx("crunch_end", (a["crunch"][2], crunch_i0))
        psi_i0 = m_idx("psi_start", (a["psi_card"][0], a["psi_card"][1]))
        psi_i1 = m_idx("psi_end", (a["psi_card"][2], psi_i0))
        bolt_i0 = m_idx("bolt_start", (a["bolt_tanks"][0], a["bolt_tanks"][1]))
        bolt_i1 = m_idx("bolt_end", (a["bolt_tanks"][2], bolt_i0))
        cable_i0 = m_idx("cable_start", (a["cable_hook"][0], a["cable_hook"][1]))
        cable_i1 = m_idx("cable_end", (a["cable_hook"][2], cable_i0))
        phone_s = round(w_s("phone_popup"), 3)
        bonk_s = round(min(total_dur - 0.35, w_e("bonk_cue") + 0.05), 3)

        summary[lang] = {
            "lang": lang,
            "voice": data["voice"],
            "vo_wav": f"voice/vo_{lang}.wav",
            "words_json": f"voice/words_{lang}.json",
            "vo_duration_s": dur,
            "recommended_total_duration_s": total_dur,
            "beats": [
                {
                    "beat": 1,
                    "name": "hook_crunch",
                    "label": "Hook + crunch",
                    "start_s": b1_s,
                    "end_s": b1_e,
                    "cues": {
                        "bedroom_drop_s": round(words[0]["start"], 3),
                        "crunch_start_s": round(words[crunch_i0]["start"], 3),
                        "crunch_end_s": round(words[crunch_i1]["end"], 3),
                        "psi_card_start_s": round(words[psi_i0]["start"], 3),
                        "psi_card_end_s": round(words[psi_i1]["end"], 3),
                    },
                },
                {
                    "beat": 2,
                    "name": "bathysphere_cutaway",
                    "label": "Bathysphere cutaway",
                    "start_s": round((b1_e + b2_s) / 2.0, 3),
                    "end_s": b2_e,
                    "speech_start_s": b2_s,
                },
                {
                    "beat": 3,
                    "name": "life_support",
                    "label": "Life support under floor",
                    "start_s": round((b2_e + b3_s) / 2.0, 3),
                    "end_s": b3_e,
                    "speech_start_s": b3_s,
                    "cues": {
                        "bolt_tanks_start_s": round(words[bolt_i0]["start"], 3),
                        "bolt_tanks_end_s": round(words[bolt_i1]["end"], 3),
                    },
                },
                {
                    "beat": 4,
                    "name": "geothermal_vent",
                    "label": "Geothermal vent + cable",
                    "start_s": round((b3_e + b4_s) / 2.0, 3),
                    "end_s": b4_e,
                    "speech_start_s": b4_s,
                    "cues": {
                        "cable_hook_start_s": round(words[cable_i0]["start"], 3),
                        "cable_hook_end_s": round(words[cable_i1]["end"], 3),
                    },
                },
                {
                    "beat": 5,
                    "name": "cozy_abyss",
                    "label": "Cozy abyss + anglerfish",
                    "start_s": round((b4_e + b5_s) / 2.0, 3),
                    "end_s": b5_e,
                    "speech_start_s": b5_s,
                },
                {
                    "beat": 6,
                    "name": "twist_bonk",
                    "label": "Silence drop + phone popup + anglerfish bonk",
                    "start_s": b6_s,
                    "end_s": total_dur,
                    "speech_start_s": b6_speech_s,
                    "speech_end_s": b6_speech_e,
                    "cues": {
                        "stop_down_start_s": stop_start,
                        "stop_down_duration_s": stop_dur,
                        "phone_popup_s": phone_s,
                        "anglerfish_bonk_s": bonk_s,
                    },
                },
            ],
            "audio_windows": {
                "interior_muffle_900hz": [
                    [round((b1_e + b2_s) / 2.0, 3), b3_e],
                    [round((b4_e + b5_s) / 2.0, 3), total_dur],
                ],
                "stop_downs": [[stop_start, stop_dur]],
            },
        }

    if write:
        out_path = VOICE_DIR / "timing_summary.json"
        out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Wrote {out_path}")
    return summary


if __name__ == "__main__":
    asyncio.run(run_all())
