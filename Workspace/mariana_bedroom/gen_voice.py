#!/usr/bin/env python3
"""Trilingual voiceover synthesis, Bus 1 vocal processing, word timestamps, and beat timing summary."""

import asyncio
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

os.environ["TEMP"] = "E:/doordie/remotion-tmp"
os.environ["TMP"] = "E:/doordie/remotion-tmp"
os.environ["HF_HOME"] = r"E:\doordie\Workspace\whisper-cache"
os.environ["HF_HUB_DISABLE_XET"] = "1"

import edge_tts

sys.path.insert(0, r"E:\doordie\Workspace")
import ffmpeg_master  # noqa: E402

ROOT = Path(r"E:\doordie\Workspace\mariana_bedroom")
VOICE_DIR = ROOT / "voice"

CASES = [
    {
        "lang": "en",
        "voice": "en-US-AndrewMultilingualNeural",
        "text": (
            "If you put your bedroom at the bottom of the Mariana Trench, the ocean crushes it flat in one millisecond. "
            "Flat walls cannot survive sixteen thousand PSI. "
            "So you rebuild the room as a thick titanium sphere with a curved acrylic dome. That's a Bathysphere. "
            "Great, except you run out of air in six hours. "
            "So you bolt oxygen tanks and CO2 scrubbers under the floor. That's Closed-Loop Life Support. "
            "Still, at two degrees Celsius you freeze solid, and solar panels are useless eleven kilometers underwater. "
            "So you hook a cable to a volcanic hydrothermal vent for infinite heat and power. That's Geothermal Harvesting. "
            "Now you have the quietest, coziest bedroom on Earth... "
            "until you get hungry, and realize no delivery driver is swimming eleven kilometers down."
        ),
    },
    {
        "lang": "hi",
        "voice": "hi-IN-MadhurNeural",
        "text": (
            "अगर आप अपना बेडरूम मरियाना ट्रेंच के तल पर रख दें, तो समुद्र का दबाव इसे एक मिलीसेकंड में चपटा कर देगा। "
            "सीधी दीवारें सोलह हज़ार पीएसआई प्रेशर नहीं झेल सकतीं। "
            "तो आप कमरे को मोटे टाइटेनियम गोले और कर्व्ड एक्रेलिक डोम में बदल देते हैं—इसे बाथिस्फीयर कहते हैं। "
            "बढ़िया, लेकिन छह घंटे में ऑक्सीजन खत्म हो जाएगी। "
            "तो आप फर्श के नीचे ऑक्सीजन टैंक और सीओटू स्क्रबर फिट करते हैं—ये है क्लोज्ड लूप लाइफ सपोर्ट। "
            "फिर भी दो डिग्री ठंड में आप जम जाएंगे, और ग्यारह किलोमीटर नीचे सोलर पैनल बेकार हैं। "
            "तो आप पास के अंडरवॉटर ज्वालामुखी वेंट से केबल जोड़कर अनलिमिटेड गर्मी और बिजली ले लेते हैं—ये है जियोथर्मल हार्वेस्टिंग। "
            "अब आपके पास दुनिया का सबसे शांत और कोज़ी बेडरूम है... "
            "बस एक दिक्कत है, रात को भूख लगी तो कोई डिलीवरी बॉय ग्यारह किलोमीटर नीचे तैरकर पिज़्ज़ा नहीं लाने वाला।"
        ),
    },
    {
        "lang": "te",
        "voice": "te-IN-MohanNeural",
        "text": (
            "మీ బెడ్‌రూమ్‌ని మరియానా ట్రెంచ్ అడుగున పెడితే, సముద్రపు ప్రెషర్ దాన్ని ఒక్క మిల్లీసెకనులో నలిపేస్తుంది. "
            "ఫ్లాట్ గోడలు పదహారు వేల పిఎస్ఐ ప్రెషర్‌ని తట్టుకోలేవు. "
            "అందుకే గదిని మందమైన టైటానియం గోళంగా, కర్వ్డ్ అక్రిలిక్ డోమ్‌తో మారుస్తారు—దీన్నే బాతిస్పియర్ అంటారు. "
            "బాగుంది, కానీ ఆరు గంటల్లో ఆక్సిజన్ అయిపోతుంది. "
            "సో ఫ్లోర్ కింద ఆక్సిజన్ ట్యాంకులు, సీఓటూ స్క్రబ్బర్లు ఫిట్ చేస్తారు—ఇదే క్లోజ్డ్ లూప్ లైఫ్ సపోర్ట్. "
            "అయినా రెండు డిగ్రీల చలిలో గడ్డకట్టుకుపోతారు, పదకొండు కిలోమీటర్ల లోతులో సోలార్ ప్యానెల్స్ పనిచేయవు. "
            "అందుకే పక్కనున్న అండర్‌వాటర్ అగ్నిపర్వత వెంట్ నుండి కేబుల్ వేసి అన్‌లిమిటెడ్ హీట్, పవర్ తీసుకుంటారు—ఇదే జియోథర్మల్ హార్వెస్టింగ్. "
            "ఇప్పుడు భూమ్మీద అత్యంత ప్రశాంతమైన, కోజీ బెడ్‌రూమ్ మీదే... "
            "కానీ ఒక్క చిన్న ప్రాబ్లమ్, రాత్రి ఆకలేస్తే ఏ డెలివరీ బాయ్ పదకొండు కిలోమీటర్లు ఈదుకుంటూ పిజ్జా తీసుకురాడు."
        ),
    },
]


async def synth_with_boundary(text: str, voice: str, boundary: str, out_mp3: Path):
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
            out_mp3.write_bytes(bytes(audio))
            return word_events, sent_events
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(0.8)
    raise last_err


def whisper_word_timestamps(wav_path: Path) -> list[dict]:
    from faster_whisper import WhisperModel
    model = WhisperModel("tiny", device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(wav_path), word_timestamps=True)
    words = []
    for seg in segments:
        for w in (seg.words or []):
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


async def run_all():
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    Path("E:/doordie/remotion-tmp").mkdir(parents=True, exist_ok=True)
    for c in CASES:
        lang = c["lang"]
        mp3_path = VOICE_DIR / f"raw_{lang}.mp3"
        wav_path = VOICE_DIR / f"vo_{lang}.wav"
        words_voice_path = VOICE_DIR / f"words_{lang}.json"
        words_root_path = ROOT / f"words_{lang}.json"

        word_events, _ = await synth_with_boundary(c["text"], c["voice"], "WordBoundary", mp3_path)
        timing_mode = "native_WordBoundary"

        ffmpeg_master.process_vo(mp3_path, wav_path)
        dur = probe_duration(wav_path)
        stats = ffmpeg_master.measure_media(wav_path)

        if len(word_events) > 0:
            words = [{"id": f"w{i}", **w} for i, w in enumerate(word_events)]
        else:
            try:
                words = whisper_word_timestamps(wav_path)
                timing_mode = "faster_whisper_tiny_int8"
            except Exception:
                words = []
            if not words:
                _, sent_events = await synth_with_boundary(c["text"], c["voice"], "SentenceBoundary", mp3_path)
                timing_mode = "proportional_SentenceBoundary_fallback" if sent_events else "proportional_duration_fallback"
                words = proportional_words_from_sentences(c["text"], sent_events, dur * 1000.0)

        payload = {
            "lang": lang,
            "voice": c["voice"],
            "rate": "+5%",
            "timing_mode": timing_mode,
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
        print(f"[{lang}] mode={timing_mode} words={len(words)} dur={dur:.3f}s lufs={stats['integrated_lufs']} tp={stats['true_peak_dbtp']}")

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


def build_timing_summary():
    anchors = {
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
    for lang, a in anchors.items():
        data = json.loads((VOICE_DIR / f"words_{lang}.json").read_text(encoding="utf-8"))
        words = data["words"]
        dur = data["duration_s"]

        def w_s(key):
            return words[_find_word_idx(words, a[key][0], a[key][1])]["start"]

        def w_e(key):
            return words[_find_word_idx(words, a[key][0], a[key][1])]["end"]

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

        crunch_i0 = _find_word_idx(words, a["crunch"][0], a["crunch"][1])
        crunch_i1 = _find_word_idx(words, a["crunch"][2], crunch_i0)
        psi_i0 = _find_word_idx(words, a["psi_card"][0], a["psi_card"][1])
        psi_i1 = _find_word_idx(words, a["psi_card"][2], psi_i0)
        bolt_i0 = _find_word_idx(words, a["bolt_tanks"][0], a["bolt_tanks"][1])
        bolt_i1 = _find_word_idx(words, a["bolt_tanks"][2], bolt_i0)
        cable_i0 = _find_word_idx(words, a["cable_hook"][0], a["cable_hook"][1])
        cable_i1 = _find_word_idx(words, a["cable_hook"][2], cable_i0)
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

    out_path = VOICE_DIR / "timing_summary.json"
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {out_path}")


if __name__ == "__main__":
    asyncio.run(run_all())
