import argparse
import html
import json
import shutil
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.captions import build_caption_groups  # noqa: E402
from lib.paths import SHARED_VENDOR_DIR  # noqa: E402
from lib.scene_js import js_seeded_fn, resolve_dimensions  # noqa: E402
from lib.schemas import validate_json  # noqa: E402

ROOT = WORKSPACE_DIR / "mariana_bedroom"
HF_DIR = ROOT / "hf"
COMP_DIR = HF_DIR / "compositions"
VOICE_DIR = ROOT / "voice"

FONT_FILES = {
    "en": ("MontserratCap", "assets/fonts/Montserrat-ExtraBold.ttf"),
    "hi": ("DevanagariCap", "assets/fonts/NotoSansDevanagari-ExtraBold.ttf"),
    "te": ("TeluguCap", "assets/fonts/NotoSansTelugu-ExtraBold.ttf"),
}

CHANNEL_HANDLES = {
    "en": "@cosmos-en",
    "hi": "@gamma-hin",
    "te": "@cosmos-tel",
}

# Default HUD copy keeps crisp English callout badges across all three languages
# (Style A invariant; pass --localize-hud to opt into Devanagari/Telugu HUD text).
HUD_COPY = {
    "en": {
        "depth_tag": "MARIANA TRENCH",
        "depth_val": "11,000M",
        "psi_title": "16,000 PSI",
        "psi_sub": "CRUSH PRESSURE",
        "bathysphere": "BATHYSPHERE",
        "life_top": "CLOSED-LOOP",
        "life_bot": "LIFE SUPPORT",
        "geo_top": "GEOTHERMAL",
        "geo_bot": "HARVESTING",
        "phone_hdr": "DEEP EATS",
        "phone_msg": "ORDER CANCELLED:",
        "phone_sub": "TOO DEEP",
        "bonk": "THUD!",
    },
    "hi": {
        "depth_tag": "MARIANA TRENCH",
        "depth_val": "11,000M",
        "psi_title": "16,000 PSI",
        "psi_sub": "CRUSH PRESSURE",
        "bathysphere": "BATHYSPHERE",
        "life_top": "CLOSED-LOOP",
        "life_bot": "LIFE SUPPORT",
        "geo_top": "GEOTHERMAL",
        "geo_bot": "HARVESTING",
        "phone_hdr": "DEEP EATS",
        "phone_msg": "ORDER CANCELLED:",
        "phone_sub": "TOO DEEP",
        "bonk": "THUD!",
    },
    "te": {
        "depth_tag": "MARIANA TRENCH",
        "depth_val": "11,000M",
        "psi_title": "16,000 PSI",
        "psi_sub": "CRUSH PRESSURE",
        "bathysphere": "BATHYSPHERE",
        "life_top": "CLOSED-LOOP",
        "life_bot": "LIFE SUPPORT",
        "geo_top": "GEOTHERMAL",
        "geo_bot": "HARVESTING",
        "phone_hdr": "DEEP EATS",
        "phone_msg": "ORDER CANCELLED:",
        "phone_sub": "TOO DEEP",
        "bonk": "THUD!",
    },
}

HUD_COPY_LOCALIZED = {
    "en": HUD_COPY["en"],
    "hi": {
        "depth_tag": "मरियाना ट्रेंच",
        "depth_val": "11,000M",
        "psi_title": "16,000 PSI",
        "psi_sub": "क्रश प्रेशर",
        "bathysphere": "बाथिस्फीयर",
        "life_top": "क्लोज्ड-लूप",
        "life_bot": "लाइफ सपोर्ट",
        "geo_top": "जियोथर्मल",
        "geo_bot": "हार्वेस्टिंग",
        "phone_hdr": "डीप ईट्स",
        "phone_msg": "ऑर्डर कैंसल:",
        "phone_sub": "बहुत गहराई",
        "bonk": "ठक!",
    },
    "te": {
        "depth_tag": "మరియానా ట్రెంచ్",
        "depth_val": "11,000M",
        "psi_title": "16,000 PSI",
        "psi_sub": "క్రష్ ప్రెషర్",
        "bathysphere": "బాతిస్పియర్",
        "life_top": "క్లోజ్డ్-లూప్",
        "life_bot": "లైఫ్ సపోర్ట్",
        "geo_top": "జియోథర్మల్",
        "geo_bot": "హార్వెస్టింగ్",
        "phone_hdr": "డీప్ ఈట్స్",
        "phone_msg": "ఆర్డర్ క్యాన్సిల్:",
        "phone_sub": "చాలా లోతు",
        "bonk": "ధబ్!",
    },
}

# Fallback beat cues (in seconds) used only before @script-i18n writes timing_summary.json
DEFAULT_TIMING = {
    "duration": 36.0,
    "beat1_drop": 0.0,
    "beat1_crush": 2.45,
    "beat1_psi": 3.70,
    "beat2_sphere": 6.40,
    "beat3_life": 12.20,
    "beat4_geo": 18.60,
    "beat4_power": 21.80,
    "beat5_cozy": 25.40,
    "beat6_quiet": 30.80,
    "beat6_twist": 31.15,
    "beat6_bonk": 34.40,
}


def load_timing_for_lang(lang: str) -> tuple[dict, list[dict]]:
    words_path = VOICE_DIR / f"words_{lang}.json"
    summary_path = VOICE_DIR / "timing_summary.json"

    words = []
    audio_dur = DEFAULT_TIMING["duration"]
    if words_path.exists():
        wdata = json.loads(words_path.read_text(encoding="utf-8"))
        validate_json(wdata, "words.schema.json", context=f"words_{lang}")
        words = wdata.get("words", [])
        if wdata.get("duration_s") or wdata.get("duration"):
            audio_dur = float(wdata.get("duration_s") or wdata.get("duration"))
        elif words:
            audio_dur = max(audio_dur, float(words[-1]["end"]) + 0.6)

    cues = dict(DEFAULT_TIMING)
    cues["duration"] = round(max(audio_dur, 30.0), 3)

    if summary_path.exists():
        sdata = json.loads(summary_path.read_text(encoding="utf-8"))
        validate_json(sdata, "timing_summary.schema.json", context="timing_summary")
        lang_entry = sdata.get(lang) or {}
        if isinstance(lang_entry, dict) and isinstance(lang_entry.get("beats"), list):
            dur_val = lang_entry.get("recommended_total_duration_s") or lang_entry.get("vo_duration_s")
            if dur_val:
                cues["duration"] = round(float(dur_val), 3)

            by_beat = {int(b["beat"]): b for b in lang_entry["beats"] if "beat" in b}
            b1 = by_beat.get(1, {})
            b2 = by_beat.get(2, {})
            b3 = by_beat.get(3, {})
            b4 = by_beat.get(4, {})
            b5 = by_beat.get(5, {})
            b6 = by_beat.get(6, {})

            b1c = b1.get("cues", {})
            b3c = b3.get("cues", {})
            b4c = b4.get("cues", {})
            b6c = b6.get("cues", {})

            cues["beat1_drop"] = float(b1c.get("bedroom_drop_s", b1.get("start_s", 0.0)))
            cues["beat1_crush"] = float(b1c.get("crunch_start_s", 3.5))
            cues["beat1_psi"] = float(b1c.get("psi_card_start_s", 7.8))
            cues["beat2_sphere"] = float(b2.get("start_s", 9.9))
            cues["beat3_life"] = float(b3.get("start_s", 16.2))
            cues["beat3_bolt"] = float(b3c.get("bolt_tanks_start_s", cues["beat3_life"] + 3.2))
            cues["beat4_geo"] = float(b4.get("start_s", 25.6))
            cues["beat4_power"] = float(b4c.get("cable_hook_start_s", cues["beat4_geo"] + 6.5))
            cues["beat4_power_end"] = float(b4c.get("cable_hook_end_s", cues["beat4_power"] + 1.2))
            cues["beat5_cozy"] = float(b5.get("start_s", 39.1))
            cues["beat6_quiet"] = float(b6c.get("stop_down_start_s", b6.get("start_s", cues["duration"] - 6.4)))
            cues["beat6_twist"] = float(b6c.get("phone_popup_s", cues["beat6_quiet"] + 0.85))
            cues["beat6_bonk"] = float(b6c.get("anglerfish_bonk_s", cues["duration"] - 0.6))
    else:
        cues["beat3_bolt"] = cues["beat3_life"] + 2.4
        cues["beat4_power_end"] = cues["beat4_power"] + 1.4

    return cues, words


def make_captions_html(groups: list[dict], lang: str, aspect: str = "9:16") -> str:
    font_family, font_src = FONT_FILES[lang]
    is_indic = lang in ("hi", "te")
    letter_spacing = "normal" if is_indic else "-0.02em"
    line_height = "1.28" if is_indic else "1.08"
    base_size = 42 if is_indic else 45
    small_size = 36 if is_indic else 39
    is_landscape = aspect == "16:9"
    cap_bottom = "14%" if is_landscape else "31.5%"
    cap_max_w = 980 if is_landscape else 616
    cap_w = 1280 if is_landscape else 720
    cap_h = 720 if is_landscape else 1280

    clips_html = []
    js_tweens = []
    for idx, g in enumerate(groups):
        cid = f"cap_{idx:03d}"
        s = g["start"]
        e = g["end"]
        d = round(max(0.18, e - s), 3)
        fsize = base_size if len(g["text"]) <= 13 else small_size
        safe_txt = html.escape(g["text"], quote=False)
        clips_html.append(
            f'    <div id="{cid}" class="clip cap-group" data-start="{s}" data-duration="{d}" data-layout-allow-safe-zone>\n'
            f'      <span id="{cid}_txt" class="cap-text" style="font-size:{fsize}px">{safe_txt}</span>\n'
            f'    </div>'
        )
        sel_js = json.dumps(f"#{cid}_txt")
        js_tweens.append(
            f'    tl.fromTo({sel_js}, {{ scale: 0.84, opacity: 0 }}, {{ scale: 1.07, opacity: 1, duration: 0.033, ease: "power2.out" }}, {s});\n'
            f'    tl.to({sel_js}, {{ scale: 1.0, duration: 0.033, ease: "power2.inOut" }}, {round(s + 0.033, 4)});\n'
            f'    tl.set({sel_js}, {{ opacity: 0, visibility: "hidden" }}, {round(max(s + 0.08, e - 0.005), 4)});'
        )

    clips_block = "\n".join(clips_html)
    tweens_block = "\n".join(js_tweens)

    return f"""<template>
  <style>
    @font-face {{
      font-family: "{font_family}";
      src: url("{font_src}") format("truetype");
      font-weight: 800;
      font-style: normal;
    }}
    #root {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      overflow: visible;
      font-family: "{font_family}", sans-serif;
    }}
    .cap-group {{
      position: absolute;
      left: 0;
      width: 100%;
      bottom: {cap_bottom};
      transform: translateY(50%);
      display: flex;
      justify-content: center;
      align-items: center;
      text-align: center;
      padding: 6px 52px;
      overflow: visible;
    }}
    .cap-text {{
      display: inline-block;
      opacity: 0;
      font-family: "{font_family}", sans-serif;
      font-weight: 800;
      line-height: {line_height};
      color: #ffffff;
      letter-spacing: {letter_spacing};
      paint-order: stroke fill;
      -webkit-text-stroke: 9px #0b0a0c;
      text-shadow:
        0 4px 0 #0b0a0c,
        0 7px 14px rgba(0, 0, 0, 0.55);
      max-width: {cap_max_w}px;
      white-space: normal;
    }}
  </style>
  <div id="root" data-composition-id="captions" data-width="{cap_w}" data-height="{cap_h}">
{clips_block}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{tweens_block}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""


def make_index_html(
    lang: str,
    cues: dict,
    scale: float = 1.0,
    localize_hud: bool = False,
    resolution: str = "720p",
    aspect: str = "9:16",
) -> str:
    """Render HyperFrames index.html (default 720x1280 @ 9:16 scale=1.0; supports 720p/1080p x 9:16/16:9)."""
    dur = cues["duration"]
    copy = (HUD_COPY_LOCALIZED if localize_hud else HUD_COPY)[lang]
    c_json = json.dumps(cues)
    channel_handle = CHANNEL_HANDLES.get(lang, "@cosmos-en")
    channel_json = json.dumps(channel_handle)
    seeded_js = js_seeded_fn(indent=6)

    w_px, h_px = resolve_dimensions(resolution=resolution, aspect=aspect, scale=scale)
    is_landscape = aspect == "16:9"
    base_hud_w = 1280 if is_landscape else 720
    base_hud_h = 720 if is_landscape else 1280
    hud_scale = w_px / base_hud_w
    cam_fov = 34 if is_landscape else 42
    hud_font_family = '"MontserratCap", "Montserrat", sans-serif'
    extra_font_face = ""
    if localize_hud and lang in ("hi", "te"):
        loc_ff, loc_src = FONT_FILES[lang]
        extra_font_face = (
            f'\n      @font-face {{\n'
            f'        font-family: "{loc_ff}";\n'
            f'        src: url("{loc_src}") format("truetype");\n'
            f'        font-weight: 800;\n'
            f'        font-style: normal;\n'
            f'      }}'
        )
        hud_font_family = f'"{loc_ff}", "MontserratCap", sans-serif'
    hud_scale_css = (
        f"\n        width: {base_hud_w}px;\n        height: {base_hud_h}px;\n        transform: scale({hud_scale:g});\n        transform-origin: top left;"
        if abs(hud_scale - 1.0) > 1e-6
        else ""
    )
    landscape_css = (
        "\n      .depth-badge { top: 44px; }"
        "\n      .speed-pill { top: 20px; }"
        "\n      .callout-wrap { top: 68px !important; }"
        "\n      #pip-psi { top: 44px; }"
        "\n      #alert-bang { top: 148px; left: 260px; }"
        "\n      #phone-popup { top: 44px; }"
        "\n      #bonk-burst { top: 280px; right: 220px; }"
        if is_landscape
        else ""
    )

    t_b1_crush = cues["beat1_crush"]
    t_b1_psi = cues["beat1_psi"]
    t_b2 = cues["beat2_sphere"]
    t_b3 = cues["beat3_life"]
    t_b4 = cues["beat4_geo"]
    t_b5 = cues["beat5_cozy"]
    t_b6_twist = cues["beat6_twist"]
    t_b6_bonk = cues["beat6_bonk"]

    d_depth = round(max(1.2, t_b1_crush - 0.15), 3)
    d_bang = round(max(0.9, t_b1_psi - t_b1_crush - 0.12), 3)
    d_psi = round(max(1.4, t_b2 - t_b1_psi - 0.10), 3)
    d_ff1 = round(max(1.0, (t_b3 - t_b2) * 0.45), 3)
    d_bathy = round(max(1.8, t_b3 - t_b2 - 0.6), 3)
    d_life = round(max(2.2, t_b4 - t_b3 - 0.6), 3)
    d_geo = round(max(2.2, t_b5 - t_b4 - 0.8), 3)
    d_phone = round(max(1.8, dur - t_b6_twist - 0.15), 3)
    d_bonk = round(max(0.45, dur - t_b6_bonk - 0.04), 3)

    return f"""<!doctype html>
<html lang="{lang}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={w_px}, height={h_px}" />
    <script src="./assets/vendor/gsap.min.js"></script>
    <script>
      window.__sceneReady = false;
      window.__hfPendingSeek = null;
      window.addEventListener("hf-seek", (e) => {{
        if (!window.__sceneReady && e && e.detail) {{
          window.__hfPendingSeek = e.detail.time;
        }}
      }});
    </script>
    <script type="importmap">
      {{
        "imports": {{
          "three": "./assets/vendor/three/build/three.module.js",
          "three/addons/": "./assets/vendor/three/examples/jsm/"
        }}
      }}
    </script>
    <style>
      @font-face {{
        font-family: "MontserratCap";
        src: url("assets/fonts/Montserrat-ExtraBold.ttf") format("truetype");
        font-weight: 800;
        font-style: normal;
      }}{extra_font_face}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{
        width: {w_px}px;
        height: {h_px}px;
        overflow: hidden;
        background: #0b1d33;
        font-family: {hud_font_family};
      }}
      #root {{
        position: relative;
        width: {w_px}px;
        height: {h_px}px;
        overflow: hidden;
      }}
      #scene3d {{
        position: absolute;
        inset: 0;
        width: {w_px}px;
        height: {h_px}px;
        display: block;
        z-index: 1;
      }}
      #hud-layer {{
        position: absolute;
        inset: 0;
        z-index: 5;
        pointer-events: none;{hud_scale_css}
      }}
      .depth-badge {{
        position: absolute;
        top: 214px;
        left: 50%;
        width: 330px;
        margin-left: -165px;
        padding: 12px 18px;
        border-radius: 20px;
        background: rgba(11, 29, 51, 0.90);
        border: 4px solid #38bdf8;
        box-shadow: 0 6px 0 #0b0a0c, 0 12px 24px rgba(0, 0, 0, 0.5);
        text-align: center;
      }}
      .depth-tag {{
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 1.5px;
        color: #7dd3fc;
      }}
      .depth-val {{
        font-size: 40px;
        font-weight: 800;
        color: #ffffff;
        paint-order: stroke fill;
        -webkit-text-stroke: 7px #0b0a0c;
        line-height: 1.08;
      }}
      .speed-pill {{
        position: absolute;
        top: 118px;
        left: 50%;
        width: 112px;
        margin-left: -56px;
        height: 44px;
        border-radius: 22px;
        background: rgba(18, 22, 28, 0.86);
        border: 3px solid #0b0a0c;
        display: flex;
        align-items: center;
        justify-content: center;
        color: #ffffff;
        font-weight: 800;
        font-size: 23px;
        letter-spacing: 2px;
        box-shadow: 0 4px 0 #0b0a0c;
      }}
      .callout-wrap {{
        position: absolute;
        left: 0;
        width: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
      }}
      .callout-big {{
        display: inline-block;
        font-weight: 800;
        font-size: 48px;
        line-height: 1.06;
        color: #fbbf24;
        paint-order: stroke fill;
        -webkit-text-stroke: 9px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c, 0 10px 18px rgba(0, 0, 0, 0.55);
        letter-spacing: 0.02em;
      }}
      .callout-cyan {{ color: #38bdf8; }}
      .callout-orange {{ color: #fb923c; }}
      .callout-red {{ color: #ef4444; font-size: 56px; }}
      #pip-psi {{
        position: absolute;
        top: 214px;
        left: 50%;
        width: 266px;
        margin-left: -133px;
        height: 214px;
        border-radius: 18px;
        background: #dbeafe;
        border: 4px solid #0b0a0c;
        box-shadow: 0 8px 0 #0b0a0c, 0 14px 26px rgba(0, 0, 0, 0.5);
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: space-between;
        padding: 10px 12px;
      }}
      .pip-title {{
        font-weight: 800;
        font-size: 27px;
        color: #ef4444;
        paint-order: stroke fill;
        -webkit-text-stroke: 5px #0b0a0c;
        line-height: 1.05;
      }}
      .pip-sub {{
        font-weight: 800;
        font-size: 19px;
        color: #0b1d33;
        letter-spacing: 0.5px;
      }}
      #alert-bang {{
        position: absolute;
        top: 295px;
        left: 112px;
        width: 84px;
        text-align: center;
        font-size: 74px;
        font-weight: 800;
        color: #ef4444;
        paint-order: stroke fill;
        -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c;
      }}
      #phone-popup {{
        position: absolute;
        top: 214px;
        left: 50%;
        width: 420px;
        margin-left: -210px;
        border-radius: 24px;
        background: #0f172a;
        border: 5px solid #0b0a0c;
        box-shadow: 0 10px 0 #0b0a0c, 0 20px 32px rgba(0, 0, 0, 0.65);
        padding: 14px 18px 16px;
      }}
      .phone-top {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 10px;
      }}
      .phone-pill {{
        background: #b91c1c;
        color: #ffffff;
        font-size: 19px;
        font-weight: 800;
        padding: 4px 12px;
        border-radius: 999px;
        letter-spacing: 0.8px;
        border: 2px solid #0b0a0c;
      }}
      .phone-depth {{
        color: #cbd5e1;
        font-size: 19px;
        font-weight: 800;
      }}
      .phone-body {{
        background: #1e293b;
        border-radius: 14px;
        border: 3px solid #334155;
        padding: 12px 14px;
        text-align: center;
      }}
      .phone-msg {{
        color: #fca5a5;
        font-size: 20px;
        font-weight: 800;
        letter-spacing: 0.5px;
      }}
      .phone-sub {{
        color: #ffffff;
        font-size: 32px;
        font-weight: 800;
        margin-top: 2px;
        paint-order: stroke fill;
        -webkit-text-stroke: 6px #0b0a0c;
      }}
      #bonk-burst {{
        position: absolute;
        top: 520px;
        right: 112px;
        width: 220px;
        text-align: center;
      }}
      #captions-host {{
        position: absolute;
        inset: 0;
        z-index: 10;{hud_scale_css}
      }}{landscape_css}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{dur}"
      data-fps="30"
      data-width="{w_px}"
      data-height="{h_px}"
    >
      <canvas id="scene3d" width="{w_px}" height="{h_px}" data-layout-allow-overflow></canvas>

      <div id="hud-layer">
        <!-- Beat 1: Depth Badge (0.15s -> crush) -->
        <div id="badge-depth" class="clip depth-badge" data-start="0.15" data-duration="{d_depth}" data-track-index="1">
          <div id="badge-depth-inner">
            <div class="depth-tag">{html.escape(copy['depth_tag'])}</div>
            <div class="depth-val">{html.escape(copy['depth_val'])}</div>
          </div>
        </div>

        <!-- Beat 1: Red ! Alert on Crush -->
        <div id="alert-bang" class="clip" data-start="{t_b1_crush}" data-duration="{d_bang}" data-track-index="2">
          <span id="alert-bang-inner" style="display:inline-block;">!</span>
        </div>

        <!-- Beat 1: 16,000 PSI PiP Diagram Card -->
        <div id="pip-psi" class="clip" data-start="{t_b1_psi}" data-duration="{d_psi}" data-track-index="1">
          <svg width="210" height="118" viewBox="0 0 210 118" xmlns="http://www.w3.org/2000/svg">
            <rect x="52" y="26" width="106" height="66" rx="6" fill="#e2a878" stroke="#0b0a0c" stroke-width="5"/>
            <line x1="52" y1="50" x2="158" y2="50" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M12 52 L34 52 L34 42 L49 59 L34 76 L34 66 L12 66 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M198 52 L176 52 L176 42 L161 59 L176 76 L176 66 L198 66 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M98 4 L98 14 L88 14 L105 25 L122 14 L112 14 L112 4 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
          </svg>
          <div class="pip-title">{html.escape(copy['psi_title'])}</div>
          <div class="pip-sub">{html.escape(copy['psi_sub'])}</div>
        </div>

        <!-- Beat 2: >> Montage Pill + BATHYSPHERE Header -->
        <div id="badge-ff1" class="clip speed-pill" data-start="{t_b2}" data-duration="{d_ff1}" data-track-index="2" data-layout-allow-safe-zone>
          <span id="badge-ff1-inner">&gt;&gt;</span>
        </div>
        <div id="badge-bathy" class="clip callout-wrap" style="top:214px;" data-start="{round(t_b2 + 0.3, 3)}" data-duration="{d_bathy}" data-track-index="1">
          <div id="badge-bathy-inner">
            <div><span class="callout-big">{html.escape(copy['bathysphere'])}</span></div>
          </div>
        </div>

        <!-- Beat 3: CLOSED-LOOP LIFE SUPPORT -->
        <div id="badge-life" class="clip callout-wrap" style="top:214px;" data-start="{round(t_b3 + 0.2, 3)}" data-duration="{d_life}" data-track-index="1">
          <div id="badge-life-inner">
            <div><span class="callout-big callout-cyan" style="font-size:44px;">{html.escape(copy['life_top'])}</span></div>
            <div><span class="callout-big callout-cyan" style="font-size:44px;">{html.escape(copy['life_bot'])}</span></div>
          </div>
        </div>

        <!-- Beat 4: GEOTHERMAL HARVESTING -->
        <div id="badge-geo" class="clip callout-wrap" style="top:214px;" data-start="{round(t_b4 + 0.35, 3)}" data-duration="{d_geo}" data-track-index="1">
          <div id="badge-geo-inner">
            <div><span class="callout-big callout-orange" style="font-size:44px;">{html.escape(copy['geo_top'])}</span></div>
            <div><span class="callout-big callout-orange" style="font-size:44px;">{html.escape(copy['geo_bot'])}</span></div>
          </div>
        </div>

        <!-- Beat 6: Phone HUD Popup (ORDER CANCELLED: TOO DEEP) -->
        <div id="phone-popup" class="clip" data-start="{t_b6_twist}" data-duration="{d_phone}" data-track-index="1">
          <div id="phone-popup-inner">
            <div class="phone-top">
              <span class="phone-pill">{html.escape(copy['phone_hdr'])}</span>
              <span class="phone-depth">-11,000 M</span>
            </div>
            <div class="phone-body">
              <div class="phone-msg">{html.escape(copy['phone_msg'])}</div>
              <div class="phone-sub">{html.escape(copy['phone_sub'])}</div>
            </div>
          </div>
        </div>

        <!-- Beat 6: Comic THUD! burst on Anglerfish Bonk -->
        <div id="bonk-burst" class="clip" data-start="{t_b6_bonk}" data-duration="{d_bonk}" data-track-index="2">
          <div id="bonk-burst-inner">
            <span class="callout-big callout-red">{html.escape(copy['bonk'])}</span>
          </div>
        </div>
      </div>

      <!-- Captions Sub-Composition -->
      <div
        id="captions-host"
        data-composition-id="captions"
        data-composition-src="compositions/captions.html"
        data-start="0"
        data-duration="{dur}"
        data-track-index="3"
        data-track-kind="captions"
        data-width="{base_hud_w}"
        data-height="{base_hud_h}"
      ></div>
    </div>

    <script>
      const tl = gsap.timeline({{ paused: true }});

      function popBadge(id, t0, dur) {{
        const inner = id + "-inner";
        const t1 = t0 + dur;
        tl.fromTo(inner, {{ scale: 0.55, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.12, ease: "power2.out" }}, t0);
        tl.to(inner, {{ scale: 0.72, opacity: 0, duration: 0.10, ease: "power2.in" }}, Math.max(t0 + 0.2, t1 - 0.10));
      }}

      popBadge("#badge-depth", 0.15, {d_depth});
      popBadge("#alert-bang", {t_b1_crush}, {d_bang});
      tl.fromTo("#pip-psi", {{ scale: 0.12, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.133, ease: "power2.out" }}, {t_b1_psi});
      tl.to("#pip-psi", {{ scale: 0.12, opacity: 0, duration: 0.10, ease: "power2.in" }}, {round(t_b1_psi + d_psi - 0.10, 3)});

      tl.fromTo("#badge-ff1-inner", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.05 }}, {t_b2});
      tl.to("#badge-ff1-inner", {{ opacity: 0, duration: 0.06 }}, {round(t_b2 + d_ff1 - 0.06, 3)});

      popBadge("#badge-bathy", {round(t_b2 + 0.3, 3)}, {d_bathy});
      popBadge("#badge-life", {round(t_b3 + 0.2, 3)}, {d_life});
      popBadge("#badge-geo", {round(t_b4 + 0.35, 3)}, {d_geo});

      tl.fromTo("#phone-popup-inner", {{ y: -24, scale: 0.72, opacity: 0 }}, {{ y: 0, scale: 1.04, opacity: 1, duration: 0.14, ease: "power2.out" }}, {t_b6_twist});
      tl.to("#phone-popup-inner", {{ scale: 1.0, duration: 0.07, ease: "power2.inOut" }}, {round(t_b6_twist + 0.14, 3)});

      popBadge("#bonk-burst", {t_b6_bonk}, {d_bonk});

      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>

    <script type="module">
      import * as THREE from "three";
      import {{ RoundedBoxGeometry }} from "three/addons/geometries/RoundedBoxGeometry.js";
      import {{ EffectComposer }} from "three/addons/postprocessing/EffectComposer.js";
      import {{ RenderPass }} from "three/addons/postprocessing/RenderPass.js";
      import {{ UnrealBloomPass }} from "three/addons/postprocessing/UnrealBloomPass.js";
      import {{ ShaderPass }} from "three/addons/postprocessing/ShaderPass.js";
      import {{ OutputPass }} from "three/addons/postprocessing/OutputPass.js";

      const CUES = {c_json};
      const CHANNEL_HANDLE = {channel_json};

      const canvas = document.getElementById("scene3d");
      const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, powerPreference: "high-performance" }});
      renderer.setPixelRatio(window.devicePixelRatio || 1);
      renderer.setSize({w_px}, {h_px}, false);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.NeutralToneMapping;
      renderer.toneMappingExposure = 1.06;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x0b1d33);
      scene.fog = new THREE.FogExp2(0x0b1d33, 0.024);

      const camera = new THREE.PerspectiveCamera({cam_fov}, {w_px} / {h_px}, 0.2, 120);

      // EffectComposer: Ink outlines + PCFShadowMap -> RenderPass -> UnrealBloomPass -> Linear Grade -> OutputPass (Neutral)
      const rt = new THREE.WebGLRenderTarget({w_px}, {h_px}, {{
        type: THREE.HalfFloatType,
        samples: renderer.capabilities.isWebGL2 ? 4 : 0,
      }});
      const composer = new EffectComposer(renderer, rt);
      composer.addPass(new RenderPass(scene, camera));

      const bloomPass = new UnrealBloomPass(new THREE.Vector2({w_px}, {h_px}), 0.34, 0.42, 1.0);
      composer.addPass(bloomPass);

      const GradeShader = {{
        uniforms: {{
          tDiffuse: {{ value: null }},
          uWarmth: {{ value: 0.0 }},
        }},
        vertexShader: `
          varying vec2 vUv;
          void main() {{
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }}
        `,
        fragmentShader: `
          uniform sampler2D tDiffuse;
          uniform float uWarmth;
          varying vec2 vUv;
          void main() {{
            vec4 col = texture2D(tDiffuse, vUv);
            // Subtle shadow lift (keep p5 >= 0.14, never crushed black) & gentle abyssal teal/warm grade, zero grain
            vec3 c = max(col.rgb, vec3(0.0));
            c = c * 1.03 + vec3(0.008, 0.014, 0.022);
            c += vec3(0.018, 0.009, -0.006) * clamp(uWarmth, 0.0, 1.0);
            gl_FragColor = vec4(c, col.a);
          }}
        `,
      }};
      const gradePass = new ShaderPass(GradeShader);
      composer.addPass(gradePass);
      composer.addPass(new OutputPass());

      // 3-step cel gradient map
      const gradData = new Uint8Array([92, 92, 92, 255, 194, 194, 194, 255, 255, 255, 255, 255]);
      const toonGrad = new THREE.DataTexture(gradData, 3, 1, THREE.RGBAFormat);
      toonGrad.minFilter = THREE.NearestFilter;
      toonGrad.magFilter = THREE.NearestFilter;
      toonGrad.needsUpdate = true;

      function celMat(hex, opts = {{}}) {{
        return new THREE.MeshToonMaterial({{
          color: hex,
          gradientMap: toonGrad,
          ...opts,
        }});
      }}

      // Custom GLSL Cel-Ramp + Abyssal Rim Fresnel ShaderMaterial (zero NaN guards!)
      function makeCelRimShader(baseHex, rimHex, rimPower = 2.6, rimStrength = 0.65) {{
        return new THREE.ShaderMaterial({{
          uniforms: {{
            uBase: {{ value: new THREE.Color(baseHex) }},
            uRim: {{ value: new THREE.Color(rimHex) }},
            uLightDir: {{ value: new THREE.Vector3(0.45, 0.78, 0.42).normalize() }},
            uRimPow: {{ value: rimPower }},
            uRimStr: {{ value: rimStrength }},
            uTime: {{ value: 0.0 }},
            uCaustic: {{ value: 0.0 }},
          }},
          vertexShader: `
            varying vec3 vNorm;
            varying vec3 vView;
            varying vec3 vWorld;
            void main() {{
              vec4 wp = modelMatrix * vec4(position, 1.0);
              vWorld = wp.xyz;
              vNorm = normalize(mat3(modelMatrix) * normal);
              vec4 mv = viewMatrix * wp;
              vView = normalize(-mv.xyz);
              gl_Position = projectionMatrix * mv;
            }}
          `,
          fragmentShader: `
            uniform vec3 uBase;
            uniform vec3 uRim;
            uniform vec3 uLightDir;
            uniform float uRimPow;
            uniform float uRimStr;
            uniform float uTime;
            uniform float uCaustic;
            varying vec3 vNorm;
            varying vec3 vView;
            varying vec3 vWorld;
            void main() {{
              vec3 n = normalize(vNorm + vec3(0.0001));
              vec3 v = normalize(vView + vec3(0.0001));
              float ndl = dot(n, uLightDir);
              float stepL = ndl > 0.35 ? 1.0 : (ndl > -0.15 ? 0.68 : 0.40);
              float fres = pow(clamp(1.0 - max(dot(n, v), 0.0), 0.0, 1.0), max(0.5, uRimPow));
              float caust = 0.0;
              if (uCaustic > 0.01) {{
                float w1 = sin(vWorld.x * 1.15 + uTime * 1.9 + sin(vWorld.z * 0.9 - uTime * 1.3));
                float w2 = sin(vWorld.z * 1.35 - uTime * 1.5 + cos(vWorld.x * 0.8 + uTime));
                caust = smoothstep(0.65, 0.98, 0.5 + 0.25 * (w1 + w2)) * uCaustic;
              }}
              vec3 col = uBase * stepL + uRim * (fres * uRimStr + caust * 0.42);
              gl_FragColor = vec4(col, 1.0);
            }}
          `,
        }});
      }}

      function addOutline(mesh, scale = 1.035) {{
        const mat = new THREE.MeshBasicMaterial({{ color: 0x0b0a0c, side: THREE.BackSide }});
        const outline = new THREE.Mesh(mesh.geometry, mat);
        outline.scale.setScalar(scale);
        outline.castShadow = false;
        outline.receiveShadow = false;
        mesh.add(outline);
        return outline;
      }}

      function addMesh(parent, geo, mat, pos, outScale = 1.032, cast = true, recv = true) {{
        const m = new THREE.Mesh(geo, mat);
        m.position.set(...pos);
        m.castShadow = cast;
        m.receiveShadow = recv;
        if (outScale > 1.0) addOutline(m, outScale);
        parent.add(m);
        return m;
      }}

      function makeRivetTex() {{
        const c = document.createElement("canvas");
        c.width = 512;
        c.height = 512;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#5c6d7e";
        ctx.fillRect(0, 0, 512, 512);
        // Panel seams
        ctx.strokeStyle = "rgba(11, 10, 12, 0.42)";
        ctx.lineWidth = 4;
        for (let i = 0; i <= 512; i += 128) {{
          ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, 512); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(512, i); ctx.stroke();
        }}
        // Rivet rows
        for (let y = 18; y < 512; y += 128) {{
          for (let x = 22; x < 512; x += 32) {{
            ctx.fillStyle = "#8ca0b3";
            ctx.beginPath(); ctx.arc(x, y, 4.5, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "rgba(11,10,12,0.5)";
            ctx.beginPath(); ctx.arc(x + 1.5, y + 1.5, 4.5, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#a3b5c7";
            ctx.beginPath(); ctx.arc(x, y, 3.8, 0, Math.PI * 2); ctx.fill();
          }}
        }}
        const tex = new THREE.CanvasTexture(c);
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(2, 2);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }}
      const titaniumTex = makeRivetTex();

      function makeSkirtTex(handle) {{
        const c = document.createElement("canvas");
        c.width = 1024;
        c.height = 256;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#5c6d7e";
        ctx.fillRect(0, 0, 1024, 256);
        // Panel seams matching titaniumTex scale across the curved hull skirt
        ctx.strokeStyle = "rgba(11, 10, 12, 0.42)";
        ctx.lineWidth = 4;
        for (let x = 0; x <= 1024; x += 256) {{
          ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, 256); ctx.stroke();
        }}
        for (let y = 0; y <= 256; y += 128) {{
          ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(1024, y); ctx.stroke();
        }}
        // Rivets along panel seams
        for (let y = 18; y < 256; y += 128) {{
          for (let x = 22; x < 1024; x += 36) {{
            ctx.fillStyle = "#8ca0b3";
            ctx.beginPath(); ctx.arc(x, y, 4.2, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "rgba(11,10,12,0.5)";
            ctx.beginPath(); ctx.arc(x + 1.5, y + 1.5, 4.2, 0, Math.PI * 2); ctx.fill();
            ctx.fillStyle = "#a3b5c7";
            ctx.beginPath(); ctx.arc(x, y, 3.5, 0, Math.PI * 2); ctx.fill();
          }}
        }}
        // Subtle diegetic industrial stencil on front-left lower titanium hull plate (18% opacity)
        ctx.save();
        const px = 252, py = 156, pw = 220, ph = 54;
        ctx.strokeStyle = "rgba(11, 10, 12, 0.16)";
        ctx.lineWidth = 1.5;
        ctx.strokeRect(px, py, pw, ph);
        ctx.strokeStyle = "rgba(235, 242, 250, 0.14)";
        ctx.lineWidth = 1;
        ctx.strokeRect(px + 2, py + 2, pw - 4, ph - 4);
        ctx.font = "700 24px ui-monospace, 'Cascadia Mono', Consolas, monospace";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillStyle = "rgba(11, 10, 12, 0.18)";
        ctx.fillText(handle, px + pw / 2 + 1, py + ph / 2 + 1);
        ctx.fillStyle = "rgba(235, 242, 250, 0.18)";
        ctx.fillText(handle, px + pw / 2, py + ph / 2);
        ctx.restore();

        const tex = new THREE.CanvasTexture(c);
        tex.wrapS = THREE.ClampToEdgeWrapping;
        tex.wrapT = THREE.ClampToEdgeWrapping;
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }}
      const tiSkirtMat = celMat(0xffffff, {{ map: makeSkirtTex(CHANNEL_HANDLE) }});

      // -----------------------------------------------------------
      // Abyssal Lighting + PCFSoftShadowMap
      // -----------------------------------------------------------
      const hemi = new THREE.HemisphereLight(0x3a7ca5, 0x091526, 0.95);
      scene.add(hemi);

      const abyssKey = new THREE.DirectionalLight(0x7cc4fa, 1.15);
      abyssKey.position.set(10, 18, 12);
      abyssKey.castShadow = true;
      abyssKey.shadow.mapSize.set(1024, 1024);
      abyssKey.shadow.camera.near = 2;
      abyssKey.shadow.camera.far = 45;
      abyssKey.shadow.camera.left = -10;
      abyssKey.shadow.camera.right = 10;
      abyssKey.shadow.camera.top = 10;
      abyssKey.shadow.camera.bottom = -10;
      abyssKey.shadow.bias = -0.0012;
      scene.add(abyssKey);

      const rimLight = new THREE.DirectionalLight(0x38bdf8, 0.72);
      rimLight.position.set(-11, 8, -10);
      scene.add(rimLight);

      // -----------------------------------------------------------
      // 1. Mariana Trench Seabed + Trench Ridges + Custom GLSL Caustics
      // -----------------------------------------------------------
      const envGroup = new THREE.Group();
      scene.add(envGroup);

      const seabedShaderMat = makeCelRimShader(0x162d47, 0x38bdf8, 3.2, 0.45);
      seabedShaderMat.uniforms.uCaustic.value = 0.75;

      // Craggy seabed slab (with gentle vertex undulation outside hero center)
      const bedGeo = new THREE.PlaneGeometry(70, 70, 36, 36);
      bedGeo.rotateX(-Math.PI / 2);
      const posAttr = bedGeo.attributes.position;
      for (let i = 0; i < posAttr.count; i++) {{
        const vx = posAttr.getX(i);
        const vz = posAttr.getZ(i);
        const dist = Math.hypot(vx, vz);
        const flatMask = Math.max(0, Math.min(1, (dist - 3.6) / 4.0));
        const h = (Math.sin(vx * 0.42) * Math.cos(vz * 0.37) * 0.55 + Math.sin(vx * 0.9 + vz * 0.7) * 0.25) * flatMask;
        posAttr.setY(i, h);
      }}
      bedGeo.computeVertexNormals();
      const seabedMesh = new THREE.Mesh(bedGeo, seabedShaderMat);
      seabedMesh.receiveShadow = true;
      envGroup.add(seabedMesh);

      // Shadow-receiving invisible contact pad under center
      const shadowPlane = new THREE.Mesh(
        new THREE.CircleGeometry(6.5, 24),
        new THREE.ShadowMaterial({{ opacity: 0.42 }})
      );
      shadowPlane.rotation.x = -Math.PI / 2;
      shadowPlane.position.y = 0.02;
      shadowPlane.receiveShadow = true;
      envGroup.add(shadowPlane);

      // Jagged Mariana Trench ridges & rock spires
      const rockMat = makeCelRimShader(0x14283f, 0x2b6cb0, 2.8, 0.52);
      const ridgeSpecs = [
        [-12, 3.2, -16, 4.8, 7.2, 3.6],
        [-5, 2.4, -20, 5.2, 5.8, 3.8],
        [4, 2.9, -19, 5.5, 6.6, 3.4],
        [13, 3.8, -16, 4.9, 8.2, 3.9],
        [-9.5, 1.4, -7.5, 2.4, 3.2, 2.2],
        [8.5, 1.5, -8.5, 2.6, 3.4, 2.4],
        [7.2, 0.9, -2.8, 1.6, 2.1, 1.5],
      ];
      for (const [rx, ry, rz, sx, sy, sz] of ridgeSpecs) {{
        const spire = new THREE.Mesh(new THREE.DodecahedronGeometry(1.0, 0), rockMat);
        spire.position.set(rx, ry, rz);
        spire.scale.set(sx, sy, sz);
        spire.rotation.set(rx * 0.07, rz * 0.09, 0.12);
        addOutline(spire, 1.025);
        envGroup.add(spire);
      }}

      // Marine snow & rising deterministic deep-ocean bubbles
{seeded_js}
      const snowGroup = new THREE.Group();
      scene.add(snowGroup);
      const snowMat = new THREE.MeshBasicMaterial({{ color: 0xa5d8ff, transparent: true, opacity: 0.48 }});
      const snowGeo = new THREE.SphereGeometry(0.032, 6, 5);
      const snowItems = [];
      for (let i = 0; i < 85; i++) {{
        const m = new THREE.Mesh(snowGeo, snowMat);
        snowGroup.add(m);
        snowItems.push({{
          mesh: m,
          x0: (seeded(i * 3) - 0.5) * 18,
          y0: seeded(i * 3 + 1) * 11,
          z0: (seeded(i * 3 + 2) - 0.5) * 14,
          spd: 0.25 + seeded(i * 5) * 0.45,
          phase: seeded(i * 7) * 6.28,
        }});
      }}

      const bubbleGroup = new THREE.Group();
      scene.add(bubbleGroup);
      const bubbleMat = new THREE.MeshBasicMaterial({{ color: 0xbae6fd, transparent: true, opacity: 0.62 }});
      const bubbleItems = [];
      for (let i = 0; i < 36; i++) {{
        const m = new THREE.Mesh(new THREE.SphereGeometry(0.05 + seeded(i * 11) * 0.06, 8, 6), bubbleMat);
        bubbleGroup.add(m);
        bubbleItems.push({{
          mesh: m,
          x0: (seeded(i * 13) - 0.5) * 11,
          y0: seeded(i * 17) * 9,
          z0: (seeded(i * 19) - 0.5) * 7,
          spd: 1.0 + seeded(i * 23) * 1.1,
        }});
      }}

      // -----------------------------------------------------------
      // 2. Beat 1: Normal Bedroom (RoundedBoxGeometry -> Crushed Flat)
      // -----------------------------------------------------------
      const bedroomGroup = new THREE.Group();
      scene.add(bedroomGroup);

      const woodMat = celMat(0xc48b5a);
      const wallMat = celMat(0xf1e6d2);
      const bedFrameMat = celMat(0x7c4d2b);
      const sheetMat = celMat(0x3b82f6);
      const pillowMat = celMat(0xf8fafc);

      // Floor, back wall, left wall (all beveled RoundedBoxGeometry!)
      addMesh(bedroomGroup, new RoundedBoxGeometry(3.8, 0.22, 3.2, 3, 0.05), woodMat, [0, 0.11, 0], 1.022);
      addMesh(bedroomGroup, new RoundedBoxGeometry(3.8, 2.55, 0.20, 3, 0.04), wallMat, [0, 1.38, -1.50], 1.022);
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.20, 2.55, 3.2, 3, 0.04), wallMat, [-1.80, 1.38, 0], 1.022);

      // Framed picture on back wall
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.86, 0.64, 0.08, 2, 0.02), bedFrameMat, [0.55, 1.72, -1.38], 1.05);
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.70, 0.48, 0.04, 2, 0.01), celMat(0x60a5fa), [0.55, 1.72, -1.34], 1.0);

      // Window on left wall
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.10, 0.96, 1.10, 2, 0.02), bedFrameMat, [-1.68, 1.56, 0.15], 1.05);
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.06, 0.80, 0.94, 2, 0.01), new THREE.MeshBasicMaterial({{ color: 0x38bdf8 }}), [-1.66, 1.56, 0.15], 1.0);

      // Normal Bed
      addMesh(bedroomGroup, new RoundedBoxGeometry(1.75, 0.34, 1.25, 3, 0.05), bedFrameMat, [-0.55, 0.38, -0.52], 1.03);
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.18, 0.95, 1.25, 3, 0.04), bedFrameMat, [-1.34, 0.68, -0.52], 1.04);
      addMesh(bedroomGroup, new RoundedBoxGeometry(1.64, 0.24, 1.15, 3, 0.06), sheetMat, [-0.54, 0.64, -0.52], 1.03);
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.40, 0.16, 0.72, 3, 0.05), pillowMat, [-1.06, 0.82, -0.52], 1.06);

      // Nightstand + Warm Desk Lamp
      addMesh(bedroomGroup, new RoundedBoxGeometry(0.62, 0.64, 0.58, 3, 0.04), bedFrameMat, [0.92, 0.52, -0.92], 1.05);
      addMesh(bedroomGroup, new THREE.CylinderGeometry(0.14, 0.18, 0.08, 12), celMat(0x475569), [0.92, 0.88, -0.92], 1.08);
      addMesh(bedroomGroup, new THREE.CylinderGeometry(0.04, 0.04, 0.26, 8), celMat(0x64748b), [0.92, 1.02, -0.92], 1.10);
      const hookLampShade = new THREE.Mesh(
        new THREE.ConeGeometry(0.24, 0.28, 12, 1, true),
        new THREE.MeshBasicMaterial({{ color: 0xffd27a, side: THREE.DoubleSide }})
      );
      hookLampShade.position.set(0.92, 1.20, -0.92);
      bedroomGroup.add(hookLampShade);

      const hookLampLight = new THREE.PointLight(0xffb347, 3.2, 6.5, 1.3);
      hookLampLight.position.set(0.92, 1.10, -0.75);
      bedroomGroup.add(hookLampLight);

      // Crush debris chunks (fly outward on Beat 1 crunch)
      const crushDebris = new THREE.Group();
      scene.add(crushDebris);
      const debrisChips = [];
      for (let i = 0; i < 16; i++) {{
        const ang = (i / 16) * Math.PI * 2;
        const m = new THREE.Mesh(
          new RoundedBoxGeometry(0.26, 0.10, 0.18, 2, 0.02),
          i % 2 === 0 ? woodMat : wallMat
        );
        addOutline(m, 1.08);
        crushDebris.add(m);
        debrisChips.push({{ mesh: m, ang, spd: 1.6 + (i % 4) * 0.55, vy: 1.8 + (i % 3) * 0.6 }});
      }}

      // -----------------------------------------------------------
      // 3. Beat 2-6: Bathysphere + Sliced Cutaway + Warm Interior + Under-Floor Bay
      // -----------------------------------------------------------
      const bathyRoot = new THREE.Group();
      scene.add(bathyRoot);

      // Heavy Seabed Steel Skid / Cradle (flanked cleanly so under-floor bay stays unobstructed!)
      const cradleMat = celMat(0x334155);
      addMesh(bathyRoot, new RoundedBoxGeometry(3.8, 0.24, 2.8, 3, 0.06), cradleMat, [0, 0.12, 0], 1.025);
      addMesh(bathyRoot, new RoundedBoxGeometry(0.32, 0.62, 1.8, 3, 0.05), cradleMat, [-1.62, 0.48, -0.35], 1.04);
      addMesh(bathyRoot, new RoundedBoxGeometry(0.32, 0.62, 1.8, 3, 0.05), cradleMat, [1.62, 0.48, -0.35], 1.04);

      const sphereCenterY = 2.38;
      const sphereGroup = new THREE.Group();
      sphereGroup.position.set(0, sphereCenterY, 0);
      bathyRoot.add(sphereGroup);

      // Shell Pivot rotated +32 deg toward front-right 3/4 camera (+X/+Z)!
      const shellPivot = new THREE.Group();
      shellPivot.rotation.y = 0.56;
      sphereGroup.add(shellPivot);

      const tiOuterMat = celMat(0xffffff, {{ map: titaniumTex }});
      const tiInnerMat = celMat(0x4b5c6e, {{ emissive: 0xffa940, emissiveIntensity: 0.0, side: THREE.BackSide }});
      const cutRimMat = celMat(0xdbe4ee);
      const rivetMat = celMat(0x1e293b);

      // Sphere bowl: thetaStart = 0.36*PI .. PI -> circular mouth at z = +r*cos(0.36*PI) facing +Z!
      const thetaStart = Math.PI * 0.36;
      const thetaLen = Math.PI - thetaStart;
      const outerR = 2.28;
      const innerR = 2.02;
      const rimZ = outerR * Math.cos(thetaStart); // ~ +0.97
      const rimRad = outerR * Math.sin(thetaStart); // ~ 2.06

      const outerGeo = new THREE.SphereGeometry(outerR, 32, 24, 0, Math.PI * 2, thetaStart, thetaLen);
      const outerShell = new THREE.Mesh(outerGeo, tiOuterMat);
      outerShell.rotation.x = Math.PI / 2; // Open mouth now faces +Z!
      outerShell.castShadow = true;
      outerShell.receiveShadow = true;
      addOutline(outerShell, 1.022);
      shellPivot.add(outerShell);

      // Inner shell lining (visible 0.26 unit wall thickness!)
      const innerGeo = new THREE.SphereGeometry(innerR, 28, 20, 0, Math.PI * 2, thetaStart, thetaLen);
      const innerShell = new THREE.Mesh(innerGeo, tiInnerMat);
      innerShell.rotation.x = Math.PI / 2;
      innerShell.receiveShadow = true;
      shellPivot.add(innerShell);

      // Visible Thick Cutaway Cross-Section Rim + Rivets flush on the sliced opening!
      const rimRingGroup = new THREE.Group();
      rimRingGroup.position.set(0, 0, rimZ * 0.96);
      shellPivot.add(rimRingGroup);
      addMesh(rimRingGroup, new THREE.TorusGeometry(rimRad * 0.96, 0.145, 12, 40), cutRimMat, [0, 0, 0], 1.022, false, true);
      for (let r = 0; r < 22; r++) {{
        const a = (r / 22) * Math.PI * 2;
        const rv = new THREE.Mesh(new THREE.SphereGeometry(0.055, 8, 6), rivetMat);
        rv.position.set(Math.cos(a) * rimRad * 0.96, Math.sin(a) * rimRad * 0.96, 0.13);
        rimRingGroup.add(rv);
      }}

      // Curved Acrylic Dome Window (curved convex cap on front mouth, transparent cyan tint!)
      const acrylicDomeMat = new THREE.MeshPhysicalMaterial({{
        color: 0xbae6fd,
        transparent: true,
        opacity: 0.15,
        roughness: 0.08,
        metalness: 0.05,
        depthWrite: false,
      }});
      const domeCap = new THREE.Mesh(
        new THREE.SphereGeometry(2.14, 28, 18, 0, Math.PI * 2, 0, thetaStart + 0.04),
        acrylicDomeMat
      );
      domeCap.rotation.x = Math.PI / 2; // Cap bulges toward +Z!
      shellPivot.add(domeCap);

      // Acrylic dome impact ring (visible during Beat 6 anglerfish bonk on right side of dome!)
      const bonkRingMat = new THREE.MeshBasicMaterial({{ color: 0x38bdf8, transparent: true, opacity: 0.0, side: THREE.DoubleSide }});
      const bonkRing = new THREE.Mesh(new THREE.RingGeometry(0.14, 0.28, 24), bonkRingMat);
      bonkRing.position.set(1.02, -0.22, 1.92);
      bonkRing.rotation.y = 0.48;
      shellPivot.add(bonkRing);

      // Interior Floor Deck (sliced cleanly along cutaway opening, local y = -0.68)
      const deckY = -0.68;
      const deckFloor = addMesh(sphereGroup, new THREE.CylinderGeometry(1.88, 1.88, 0.14, 28), celMat(0xc48b5a), [0, deckY, -0.08], 1.02, false, true);

      // Cozy Interior Props (Warm Lamp, Cozy Bed, Rug, Wall Art)
      const cozyGroup = new THREE.Group();
      cozyGroup.position.set(0, deckY + 0.07, 0);
      sphereGroup.add(cozyGroup);

      // Cozy Bed inside Bathysphere (back-left, clearly visible through +32 deg cutaway!)
      addMesh(cozyGroup, new RoundedBoxGeometry(1.52, 0.24, 0.94, 3, 0.04), bedFrameMat, [-0.38, 0.12, -0.35], 1.03);
      addMesh(cozyGroup, new RoundedBoxGeometry(1.44, 0.18, 0.86, 3, 0.05), celMat(0x2563eb), [-0.37, 0.32, -0.35], 1.03);
      addMesh(cozyGroup, new RoundedBoxGeometry(0.36, 0.14, 0.62, 3, 0.05), pillowMat, [-0.88, 0.45, -0.35], 1.06);

      // Warm Rug on floor
      addMesh(cozyGroup, new RoundedBoxGeometry(1.18, 0.03, 0.78, 2, 0.015), celMat(0xd97706), [0.35, 0.015, 0.40], 1.04, false, true);

      // Nightstand + Warm Glowing Desk Lamp (#FFB347 HDR emissive!)
      addMesh(cozyGroup, new RoundedBoxGeometry(0.48, 0.46, 0.44, 3, 0.04), bedFrameMat, [0.76, 0.23, -0.45], 1.05);
      addMesh(cozyGroup, new THREE.CylinderGeometry(0.11, 0.14, 0.06, 10), celMat(0x475569), [0.76, 0.49, -0.45], 1.08);
      addMesh(cozyGroup, new THREE.CylinderGeometry(0.03, 0.03, 0.22, 8), celMat(0x94a3b8), [0.76, 0.62, -0.45], 1.10);
      const sphereLampMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(1.6, 1.12, 0.42) }});
      const sphereLampShade = new THREE.Mesh(new THREE.ConeGeometry(0.22, 0.26, 12), sphereLampMat);
      sphereLampShade.position.set(0.76, 0.80, -0.45);
      cozyGroup.add(sphereLampShade);

      // Warm Interior PointLights (#FFB347 -> surges brighter on geothermal power!)
      const cozyLight = new THREE.PointLight(0xffb347, 2.8, 8.0, 1.3);
      cozyLight.position.set(0.35, 1.45, 0.10);
      cozyGroup.add(cozyLight);

      const ceilingStripMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(1.25, 0.92, 0.38) }});
      const ceilingStrip = new THREE.Mesh(new RoundedBoxGeometry(1.15, 0.06, 0.12, 2, 0.02), ceilingStripMat);
      ceilingStrip.position.set(0, 1.62, -0.15);
      sphereGroup.add(ceilingStrip);

      // -----------------------------------------------------------
      // 4. Beat 3: Under-Floor Closed-Loop Life Support Bay
      // -----------------------------------------------------------
      const lifeGroup = new THREE.Group();
      sphereGroup.add(lifeGroup);

      // Curved belly hatch plate matching sphere contour (slides open on Beat 3!)
      const lowerSkirt = addMesh(
        shellPivot,
        new THREE.CylinderGeometry(1.94, 1.64, 0.86, 24, 1, false, -Math.PI * 0.34, Math.PI * 0.68),
        tiSkirtMat,
        [0, -1.14, 0.12],
        1.022
      );

      // Glowing Blue O2 Cylinders (left under-floor bay, clearly visible forward at z = +0.55)
      const o2TankMat = celMat(0x0284c7);
      const o2GlowMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(0.25, 1.45, 2.0) }});
      for (let i = 0; i < 3; i++) {{
        const tx = -0.68 + i * 0.34;
        const tank = addMesh(lifeGroup, new THREE.CylinderGeometry(0.135, 0.135, 0.82, 12), o2TankMat, [tx, -1.24, 0.56], 1.07);
        tank.rotation.z = Math.PI / 2;
        tank.rotation.y = 0.45;
        const band = new THREE.Mesh(new THREE.CylinderGeometry(0.144, 0.144, 0.11, 12), o2GlowMat);
        band.rotation.z = Math.PI / 2;
        band.rotation.y = 0.45;
        band.position.set(tx, -1.24, 0.56);
        lifeGroup.add(band);
      }}

      // Bubbling Green CO2 Scrubbers (right under-floor bay, clearly visible at x = +0.42, +0.86, z = +0.58)
      const co2BodyMat = celMat(0x16a34a, {{ transparent: true, opacity: 0.82 }});
      const co2GlowMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(0.35, 1.75, 0.55) }});
      const scrubberBubbles = [];
      for (const sx of [0.42, 0.84]) {{
        addMesh(lifeGroup, new THREE.CylinderGeometry(0.17, 0.17, 0.68, 12), co2BodyMat, [sx, -1.22, 0.54], 1.06);
        addMesh(lifeGroup, new RoundedBoxGeometry(0.38, 0.08, 0.38, 2, 0.02), celMat(0x334155), [sx, -1.58, 0.54], 1.06);
        addMesh(lifeGroup, new RoundedBoxGeometry(0.38, 0.08, 0.38, 2, 0.02), celMat(0x334155), [sx, -0.86, 0.54], 1.06);
        for (let b = 0; b < 5; b++) {{
          const bm = new THREE.Mesh(new THREE.SphereGeometry(0.036, 6, 5), co2GlowMat);
          lifeGroup.add(bm);
          scrubberBubbles.push({{ mesh: bm, x: sx + ((b % 3) - 1) * 0.05, z: 0.54 + ((b % 2) - 0.5) * 0.06, phase: b * 0.2 }});
        }}
      }}

      // Animated Glowing Airflow Arrows (flowing up from under-floor bay into bedroom)
      const airflowArrows = [];
      const arrowMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(0.35, 1.65, 2.0), transparent: true, opacity: 0.95 }});
      for (let a = 0; a < 6; a++) {{
        const cone = new THREE.Mesh(new THREE.ConeGeometry(0.10, 0.26, 8), arrowMat);
        lifeGroup.add(cone);
        airflowArrows.push({{ mesh: cone, lane: a % 2 === 0 ? -0.35 : 0.62, phase: (a % 3) / 3 }});
      }}

      const lifeLight = new THREE.PointLight(0x38bdf8, 0.0, 5.5, 1.4);
      lifeLight.position.set(0.2, -1.25, 1.35);
      sphereGroup.add(lifeLight);

      // -----------------------------------------------------------
      // 5. Beat 4: Black-Smoker Volcanic Vent + Armored Power Cable
      // -----------------------------------------------------------
      const ventGroup = new THREE.Group();
      ventGroup.position.set(-2.95, 0, 0.72);
      scene.add(ventGroup);

      const basaltMat = makeCelRimShader(0x1e242d, 0xff5a1f, 2.2, 0.55);
      addMesh(ventGroup, new THREE.CylinderGeometry(0.62, 1.25, 1.45, 9), basaltMat, [0, 0.72, 0], 1.03);
      addMesh(ventGroup, new THREE.CylinderGeometry(0.44, 0.68, 1.35, 8), basaltMat, [0.06, 1.98, -0.04], 1.035);
      addMesh(ventGroup, new THREE.CylinderGeometry(0.32, 0.46, 0.80, 8), basaltMat, [0.04, 2.92, 0], 1.04);

      // Glowing Lava-Orange Core inside vent throat & fissures!
      const lavaMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(2.2, 0.78, 0.14) }});
      const lavaCore = new THREE.Mesh(new THREE.SphereGeometry(0.32, 12, 10), lavaMat);
      lavaCore.position.set(0.04, 3.28, 0);
      ventGroup.add(lavaCore);
      for (const fy of [1.1, 2.0, 2.65]) {{
        const crack = new THREE.Mesh(new RoundedBoxGeometry(0.22, 0.34, 0.20, 2, 0.04), lavaMat);
        crack.position.set(0.40, fy, 0.38);
        crack.rotation.z = 0.25;
        ventGroup.add(crack);
      }}

      const ventLight = new THREE.PointLight(0xff6b2b, 4.5, 9.5, 1.3);
      ventLight.position.set(0.2, 3.4, 0.4);
      ventGroup.add(ventLight);

      // Black-smoker mineral smoke plumes
      const smokePuffs = [];
      const smokeMat = celMat(0x1f2937, {{ transparent: true, opacity: 0.78 }});
      for (let i = 0; i < 14; i++) {{
        const puff = new THREE.Mesh(new THREE.DodecahedronGeometry(0.26 + (i % 3) * 0.08, 1), smokeMat);
        ventGroup.add(puff);
        smokePuffs.push({{ mesh: puff, phase: i / 14, driftX: (seeded(i * 31) - 0.4) * 0.8, driftZ: (seeded(i * 37) - 0.5) * 0.6 }});
      }}

      // Armored Power Cable (connects Vent Clamp -> Bathysphere left power port)
      const cableCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(-2.55, 1.25, 0.72),
        new THREE.Vector3(-2.25, 0.68, 0.65),
        new THREE.Vector3(-2.05, 1.18, 0.45),
        new THREE.Vector3(-1.95, 1.92, 0.30),
      ]);
      const cableGroup = new THREE.Group();
      scene.add(cableGroup);
      const cableMesh = addMesh(cableGroup, new THREE.TubeGeometry(cableCurve, 24, 0.085, 8, false), celMat(0xf59e0b), [0, 0, 0], 1.12);
      const cablePlug = addMesh(cableGroup, new RoundedBoxGeometry(0.32, 0.28, 0.28, 2, 0.04), celMat(0xfbbf24), [-1.95, 1.92, 0.30], 1.10);
      const cablePulseOrb = new THREE.Mesh(new THREE.SphereGeometry(0.14, 10, 8), new THREE.MeshBasicMaterial({{ color: new THREE.Color(2.0, 1.4, 0.35) }}));
      cableGroup.add(cablePulseOrb);

      // -----------------------------------------------------------
      // 6. Beat 5-6: Articulated Cel-Shaded Character with Headphones!
      // -----------------------------------------------------------
      const charGroup = new THREE.Group();
      // Seated/lounging cozily on the Bathysphere bed
      charGroup.position.set(-0.32, 0.42, -0.26);
      charGroup.rotation.y = 0.52;
      cozyGroup.add(charGroup);

      const hoodieMat = celMat(0xe85d3f);
      const pantsMat = celMat(0x1e293b);
      const skinMat = celMat(0xf4c39c);
      const hairMat = celMat(0x1c1512);
      const hpBandMat = celMat(0x334155);
      const hpCupMat = celMat(0x38bdf8);

      // Legs stretched cozily on bed
      addMesh(charGroup, new RoundedBoxGeometry(0.18, 0.17, 0.52, 3, 0.05), pantsMat, [-0.11, 0.09, 0.26], 1.06);
      addMesh(charGroup, new RoundedBoxGeometry(0.18, 0.17, 0.52, 3, 0.05), pantsMat, [0.11, 0.09, 0.26], 1.06);
      addMesh(charGroup, new RoundedBoxGeometry(0.16, 0.16, 0.18, 3, 0.05), celMat(0xf8fafc), [-0.11, 0.10, 0.54], 1.08);
      addMesh(charGroup, new RoundedBoxGeometry(0.16, 0.16, 0.18, 3, 0.05), celMat(0xf8fafc), [0.11, 0.10, 0.54], 1.08);

      // Upper body pivot (bobs gently to music!)
      const charUpper = new THREE.Group();
      charUpper.position.set(0, 0.16, -0.02);
      charGroup.add(charUpper);

      addMesh(charUpper, new RoundedBoxGeometry(0.42, 0.48, 0.26, 3, 0.06), hoodieMat, [0, 0.24, 0], 1.05);
      // Arms holding glowing smartphone
      const armL = addMesh(charUpper, new RoundedBoxGeometry(0.13, 0.34, 0.13, 3, 0.04), hoodieMat, [-0.24, 0.24, 0.12], 1.08);
      armL.rotation.x = -0.82; armL.rotation.z = -0.20;
      const armR = addMesh(charUpper, new RoundedBoxGeometry(0.13, 0.34, 0.13, 3, 0.04), hoodieMat, [0.24, 0.24, 0.12], 1.08);
      armR.rotation.x = -0.82; armR.rotation.z = 0.20;

      // Glowing Smartphone in hands
      const phoneMesh = addMesh(charUpper, new RoundedBoxGeometry(0.18, 0.03, 0.28, 2, 0.01), celMat(0x0f172a), [0, 0.22, 0.34], 1.12);
      phoneMesh.rotation.x = -0.9;
      const phoneScreen = new THREE.Mesh(
        new THREE.PlaneGeometry(0.14, 0.23),
        new THREE.MeshBasicMaterial({{ color: new THREE.Color(0.28, 0.68, 0.95) }})
      );
      phoneScreen.rotation.x = -Math.PI / 2;
      phoneScreen.position.y = 0.018;
      phoneMesh.add(phoneScreen);

      // Head Group (turns & tilts for expressions!)
      const headGroup = new THREE.Group();
      headGroup.position.set(0, 0.62, 0.03);
      charUpper.add(headGroup);

      addMesh(headGroup, new THREE.SphereGeometry(0.21, 16, 14), skinMat, [0, 0, 0], 1.06);
      const hairCap = addMesh(headGroup, new THREE.SphereGeometry(0.22, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.56), hairMat, [0, 0.02, -0.02], 1.06);
      hairCap.rotation.x = -0.25;

      // Expressive Eyes & Eyebrows
      const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.028, 8, 8), new THREE.MeshBasicMaterial({{ color: 0x0b0a0c }}));
      eyeL.position.set(-0.072, 0.02, 0.195);
      const eyeR = eyeL.clone();
      eyeR.position.x = 0.072;
      headGroup.add(eyeL, eyeR);

      const browMat = new THREE.MeshBasicMaterial({{ color: 0x0b0a0c }});
      const browL = new THREE.Mesh(new RoundedBoxGeometry(0.068, 0.018, 0.02, 1, 0.004), browMat);
      browL.position.set(-0.072, 0.068, 0.198);
      const browR = browL.clone();
      browR.position.x = 0.072;
      headGroup.add(browL, browR);

      // Chunky Over-Ear Headphones!
      const hpBand = addMesh(headGroup, new THREE.TorusGeometry(0.23, 0.032, 8, 20, Math.PI), hpBandMat, [0, 0.02, 0], 1.08);
      addMesh(headGroup, new THREE.CylinderGeometry(0.088, 0.088, 0.07, 14), hpCupMat, [-0.22, 0.0, 0], 1.09).rotation.z = Math.PI / 2;
      addMesh(headGroup, new THREE.CylinderGeometry(0.088, 0.088, 0.07, 14), hpCupMat, [0.22, 0.0, 0], 1.09).rotation.z = Math.PI / 2;

      // -----------------------------------------------------------
      // 7. Beat 5-6: Bioluminescent Anglerfish + Bonk Physics!
      // -----------------------------------------------------------
      const anglerGroup = new THREE.Group();
      anglerGroup.scale.setScalar(0.82);
      scene.add(anglerGroup);

      const anglerBodyMat = makeCelRimShader(0x2c3e5e, 0x22d3ee, 2.2, 0.72);
      const anglerFinMat = celMat(0x38bdf8, {{ transparent: true, opacity: 0.78 }});
      const anglerCore = new THREE.Group();
      anglerGroup.add(anglerCore);

      // Bulbous body
      const aBody = addMesh(anglerCore, new THREE.SphereGeometry(0.46, 16, 14), anglerBodyMat, [0, 0, 0], 1.045);
      aBody.scale.set(0.88, 0.94, 1.18);

      // Big protruding lower jaw + tiny white teeth
      const jaw = addMesh(anglerCore, new RoundedBoxGeometry(0.54, 0.18, 0.42, 3, 0.05), anglerBodyMat, [0, -0.20, 0.34], 1.06);
      jaw.rotation.x = -0.22;
      const toothMat = celMat(0xf8fafc);
      for (const tx of [-0.16, -0.05, 0.05, 0.16]) {{
        const tooth = new THREE.Mesh(new THREE.ConeGeometry(0.032, 0.10, 6), toothMat);
        tooth.position.set(tx, -0.08, 0.50);
        anglerCore.add(tooth);
      }}

      // Angler eyes
      for (const ex of [-0.24, 0.24]) {{
        const sclera = new THREE.Mesh(new THREE.SphereGeometry(0.085, 10, 8), toothMat);
        sclera.position.set(ex, 0.14, 0.34);
        const pupil = new THREE.Mesh(new THREE.SphereGeometry(0.042, 8, 8), new THREE.MeshBasicMaterial({{ color: 0x0b0a0c }}));
        pupil.position.set(ex * 1.05, 0.14, 0.41);
        anglerCore.add(sclera, pupil);
      }}

      // Tail fin + pectoral fins
      const tailFin = addMesh(anglerCore, new RoundedBoxGeometry(0.05, 0.46, 0.36, 2, 0.02), anglerFinMat, [0, 0, -0.62], 1.08);
      const finL = addMesh(anglerCore, new RoundedBoxGeometry(0.28, 0.18, 0.04, 2, 0.02), anglerFinMat, [-0.46, -0.04, 0.04], 1.08);
      const finR = addMesh(anglerCore, new RoundedBoxGeometry(0.28, 0.18, 0.04, 2, 0.02), anglerFinMat, [0.46, -0.04, 0.04], 1.08);

      // Bioluminescent Antenna + Glowing Cyan-Teal Lure Bulb!
      const stalkCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0, 0.36, 0.12),
        new THREE.Vector3(0, 0.68, 0.38),
        new THREE.Vector3(0, 0.52, 0.72),
      ]);
      addMesh(anglerCore, new THREE.TubeGeometry(stalkCurve, 14, 0.024, 6, false), celMat(0x94a3b8), [0, 0, 0], 1.15);
      const lureMat = new THREE.MeshBasicMaterial({{ color: new THREE.Color(0.35, 1.95, 2.15) }});
      const lureBulb = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 10), lureMat);
      lureBulb.position.set(0, 0.50, 0.74);
      anglerCore.add(lureBulb);

      const lureLight = new THREE.PointLight(0x22d3ee, 2.6, 5.5, 1.4);
      lureLight.position.set(0, 0.50, 0.80);
      anglerCore.add(lureLight);

      // -----------------------------------------------------------
      // Deterministic Math Helpers
      // -----------------------------------------------------------
      const clamp01 = (v) => Math.max(0, Math.min(1, v));
      const lerp = (a, b, t) => a + (b - a) * t;
      const smoother = (t) => {{
        t = clamp01(t);
        return t * t * t * (t * (t * 6 - 15) + 10);
      }};
      const ramp = (t, t0, t1) => smoother((t - t0) / Math.max(0.001, t1 - t0));

      function renderAt(t) {{
        // Shader time updates
        seabedShaderMat.uniforms.uTime.value = t;
        rockMat.uniforms.uTime.value = t;
        anglerBodyMat.uniforms.uTime.value = t;

        // Marine snow & deep-ocean bubbles (always alive so zero static holds!)
        for (const s of snowItems) {{
          const sy = ((s.y0 - t * s.spd) % 11 + 11) % 11 - 0.5;
          const sx = s.x0 + Math.sin(t * 0.9 + s.phase) * 0.35;
          s.mesh.position.set(sx, sy, s.z0);
        }}
        for (const b of bubbleItems) {{
          const by = ((b.y0 + t * b.spd) % 9 + 9) % 9 - 0.2;
          const bx = b.x0 + Math.sin(t * 2.4 + b.y0) * 0.14;
          b.mesh.position.set(bx, by, b.z0);
        }}

        // -----------------------------------------------------------
        // Beat 1: Bedroom Drop -> 16,000 PSI Metallic Crunch
        // -----------------------------------------------------------
        const tDropEnd = 0.85;
        const dropP = clamp01(t / tDropEnd);
        const dropY = t < tDropEnd ? lerp(8.5, 0.0, dropP * dropP) : 0.0;

        const crushAmt = ramp(t, CUES.beat1_crush, CUES.beat1_crush + 0.14);
        const bathyShow = ramp(t, CUES.beat2_sphere, CUES.beat2_sphere + 0.65);

        bedroomGroup.visible = bathyShow < 0.82;
        bedroomGroup.position.y = dropY;
        // Squash flat to 0.085 height on crunch, widening slightly for crushed plank continuity!
        const crushScaleY = lerp(1.0, 0.085, crushAmt);
        const crushScaleXZ = lerp(1.0, 1.16, crushAmt);
        bedroomGroup.scale.set(
          crushScaleXZ * (1.0 - bathyShow * 0.5),
          crushScaleY * (1.0 - bathyShow * 0.5),
          crushScaleXZ * (1.0 - bathyShow * 0.5)
        );
        hookLampLight.intensity = 3.2 * (1.0 - crushAmt);

        // Debris burst on crush impact
        const debT = (t - CUES.beat1_crush) / 1.15;
        crushDebris.visible = debT >= 0.0 && debT <= 1.0;
        if (crushDebris.visible) {{
          for (const d of debrisChips) {{
            const rad = 0.8 + debT * d.spd * 2.1;
            const py = Math.max(0.06, 0.6 + d.vy * debT - 2.4 * debT * debT);
            d.mesh.position.set(Math.cos(d.ang) * rad, py, Math.sin(d.ang) * rad);
            d.mesh.rotation.set(debT * 5.0, d.ang, debT * 4.2);
          }}
        }}

        // -----------------------------------------------------------
        // Beat 2-6: Bathysphere Morph, Under-Floor Bay & Geothermal Warmth
        // -----------------------------------------------------------
        bathyRoot.visible = bathyShow > 0.02;
        const sphereAssemble = ramp(t, CUES.beat2_sphere, CUES.beat2_sphere + 0.85);
        bathyRoot.scale.setScalar(lerp(0.05, 1.0, sphereAssemble));

        // Under-floor skirt slides open during Beat 3 (Life Support), tanks bolt in at beat3_bolt
        const lifeOpen = ramp(t, CUES.beat3_life, CUES.beat3_life + 0.55) * (1.0 - ramp(t, CUES.beat4_geo - 0.35, CUES.beat4_geo + 0.2));
        const boltIn = ramp(t, CUES.beat3_bolt || (CUES.beat3_life + 2.0), (CUES.beat3_bolt || (CUES.beat3_life + 2.0)) + 0.65);
        lifeGroup.visible = lifeOpen > 0.03;
        lifeGroup.position.y = lerp(-0.9, 0.0, boltIn);
        lifeGroup.scale.setScalar(lerp(0.72, 1.0, boltIn));
        lowerSkirt.position.set(0, -1.14 - lifeOpen * 1.1, 0.12 - lifeOpen * 0.4);
        lowerSkirt.scale.setScalar(Math.max(0.05, 1.0 - lifeOpen * 0.92));
        lowerSkirt.visible = lifeOpen < 0.88;
        lifeLight.intensity = lifeOpen * (2.2 + boltIn * 3.0);

        // Animate scrubber bubbles & airflow arrows
        for (const sb of scrubberBubbles) {{
          const u = (t * 1.4 + sb.phase) % 1.0;
          sb.mesh.position.set(sb.x, lerp(-1.50, -0.92, u), sb.z);
        }}
        for (const ar of airflowArrows) {{
          const u = (t * 1.15 + ar.phase) % 1.0;
          ar.mesh.position.set(ar.lane + Math.sin(u * 4.0) * 0.05, lerp(-1.35, -0.35, u), 0.72);
          ar.mesh.scale.setScalar((0.85 + Math.sin(u * Math.PI) * 0.35) * lifeOpen);
        }}

        // Beat 4: Volcanic Vent & Geothermal Cable Snap -> Floods Cozy Golden Light!
        const geoVis = ramp(t, CUES.beat4_geo - 0.8, CUES.beat4_geo);
        ventGroup.visible = geoVis > 0.02;
        ventGroup.position.y = lerp(-4.2, 0.0, geoVis);

        const pwrSnap = ramp(t, CUES.beat4_power - 0.25, CUES.beat4_power_end || (CUES.beat4_power + 0.65));
        cableGroup.visible = pwrSnap > 0.02 && t >= CUES.beat4_geo - 0.2;
        const ventAnchorX = -2.55, ventAnchorY = 1.25, ventAnchorZ = 0.72;
        cableGroup.position.set(ventAnchorX * (1 - pwrSnap), ventAnchorY * (1 - pwrSnap), ventAnchorZ * (1 - pwrSnap));
        cableGroup.scale.setScalar(lerp(0.05, 1.0, pwrSnap));
        const pulseU = (t * 1.35) % 1.0;
        const pPt = cableCurve.getPoint(pulseU);
        cablePulseOrb.position.copy(pPt);
        cablePulseOrb.visible = pwrSnap > 0.85;

        // Smoke plumes from volcanic vent
        for (const sp of smokePuffs) {{
          const u = (t * 0.42 + sp.phase) % 1.0;
          sp.mesh.position.set(0.06 + sp.driftX * u, 3.45 + u * 4.2, sp.driftZ * u);
          sp.mesh.scale.setScalar(0.5 + u * 1.9);
        }}
        lavaCore.scale.setScalar(0.92 + Math.sin(t * 7.5) * 0.10);
        ventLight.intensity = 3.8 + Math.sin(t * 7.5) * 0.8;

        // Interior warmth surge when geothermal cable snaps in!
        const warmFlood = ramp(t, CUES.beat4_power, (CUES.beat4_power_end || CUES.beat4_power + 0.55) + 0.35);
        cozyLight.intensity = lerp(1.4, 3.8, warmFlood);
        tiInnerMat.emissiveIntensity = lerp(0.08, 0.36, warmFlood);
        gradePass.uniforms.uWarmth.value = warmFlood * 0.85;

        // -----------------------------------------------------------
        // Beat 5-6: Character Cozy Bob -> Quiet Check -> Blank Stare
        // -----------------------------------------------------------
        const quietP = ramp(t, CUES.beat6_quiet, CUES.beat6_quiet + 0.2);
        const twistP = ramp(t, CUES.beat6_twist, CUES.beat6_twist + 0.18);
        const bobAmp = 0.035 * (1.0 - twistP);
        charUpper.position.y = 0.16 + Math.sin(t * 5.6) * bobAmp;
        charUpper.rotation.z = Math.sin(t * 2.8) * 0.05 * (1.0 - twistP);

        // Head turns from cozy music toward phone, then blankly forward on twist!
        headGroup.rotation.y = lerp(Math.sin(t * 2.8) * 0.12, 0.28, twistP);
        headGroup.rotation.x = lerp(0.14 + Math.sin(t * 5.6) * 0.05, 0.02, twistP);
        // Wide blank stare eyes on twist
        const eyeScale = lerp(1.0, 1.48, twistP);
        eyeL.scale.setScalar(eyeScale);
        eyeR.scale.setScalar(eyeScale);
        browL.position.y = lerp(0.068, 0.088, twistP);
        browR.position.y = lerp(0.068, 0.088, twistP);

        // -----------------------------------------------------------
        // Beat 5-6: Bioluminescent Anglerfish Swim + Glass Bonk!
        // -----------------------------------------------------------
        const angShow = t >= CUES.beat5_cozy - 0.8;
        anglerGroup.visible = angShow;
        const lurePulse = 0.9 + Math.sin(t * 8.0) * 0.16;
        lureBulb.scale.setScalar(lurePulse);
        lureLight.intensity = 2.4 + Math.sin(t * 8.0) * 0.6;
        tailFin.rotation.y = Math.sin(t * 9.0) * 0.36;
        finL.rotation.z = Math.sin(t * 6.5) * 0.25;
        finR.rotation.z = -Math.sin(t * 6.5) * 0.25;

        if (t < CUES.beat6_bonk - 0.55) {{
          // Smooth swim well clear in front of acrylic dome & titanium rim
          const u = clamp01((t - CUES.beat5_cozy) / Math.max(1.0, (CUES.beat6_bonk - 0.55) - CUES.beat5_cozy));
          const ax = lerp(0.15, 2.7, u);
          const ay = 2.48 + Math.sin(t * 2.4) * 0.16;
          const az = 3.25 + Math.sin(u * Math.PI) * 0.25;
          anglerGroup.position.set(ax, ay, az);
          anglerGroup.rotation.y = Math.PI * 0.36;
          anglerCore.scale.set(1, 1, 1);
        }} else if (t < CUES.beat6_bonk) {{
          // Darts back toward right edge of acrylic dome (clear of character sightline!)
          const u = smoother((t - (CUES.beat6_bonk - 0.55)) / 0.55);
          anglerGroup.position.set(lerp(2.7, 2.12, u), lerp(2.48, 2.15, u), lerp(3.25, 1.88, u));
          anglerGroup.rotation.y = lerp(Math.PI * 0.36, -Math.PI * 0.36, u);
          anglerCore.scale.set(1, 1, 1);
        }} else {{
          // BONK! Face & glowing lure squish against right side of dome, leaving character completely clear!
          const dt = t - CUES.beat6_bonk;
          const decay = Math.exp(-dt * 5.2);
          const bounce = Math.sin(dt * 18.0) * 0.16 * decay;
          anglerGroup.position.set(2.12 + Math.abs(bounce) * 0.85, 2.15 - Math.min(0.15, dt * 0.12), 1.88 + Math.abs(bounce) * 0.65);
          anglerGroup.rotation.y = -Math.PI * 0.36 + dt * 0.16;
          const sqZ = 1.0 - Math.max(0, Math.cos(dt * 16.0)) * 0.34 * decay;
          const sqXY = 1.0 + (1.0 - sqZ) * 0.65;
          anglerCore.scale.set(sqXY, sqXY, sqZ);
        }}

        // Acrylic dome impact ring flash on bonk
        const bonkRingT = (t - CUES.beat6_bonk) / 0.55;
        bonkRingMat.opacity = bonkRingT >= 0 && bonkRingT <= 1 ? (1.0 - bonkRingT) * 0.9 : 0.0;
        bonkRing.scale.setScalar(1.0 + Math.max(0, bonkRingT) * 3.8);

        // -----------------------------------------------------------
        // Dynamic 35-42 deg 3/4 Perspective Camera Choreography
        // -----------------------------------------------------------
        let camX = 7.4, camY = 3.8, camZ = 10.2, lookX = 0, lookY = 1.4, lookZ = 0;

        if (t < CUES.beat1_crush) {{
          // Beat 1a: 3/4 view tracking normal bedroom dropping onto seabed
          const p = smoother(t / Math.max(0.5, CUES.beat1_crush));
          camX = lerp(7.8, 6.6, p);
          camY = lerp(5.8, 3.6, p);
          camZ = lerp(10.8, 9.2, p);
          lookY = lerp(3.4, 1.1, ramp(t, 0.0, 0.95));
        }} else if (t < CUES.beat2_sphere) {{
          // Beat 1b: Push slightly + angle on crushed bedroom & 16,000 PSI reveal
          const p = (t - CUES.beat1_crush) / Math.max(0.5, CUES.beat2_sphere - CUES.beat1_crush);
          camX = lerp(6.6, 7.6, p);
          camY = lerp(3.6, 4.1, p);
          camZ = lerp(9.2, 10.4, p);
          lookY = lerp(1.1, 1.4, p);
        }} else if (t < CUES.beat2_sphere + 0.40) {{
          // 12f whip-pan to front-right 36 deg 3/4 Bathysphere cutaway angle
          const p = smoother((t - CUES.beat2_sphere) / 0.40);
          camX = lerp(7.6, 5.2, p);
          camY = lerp(4.1, 3.5, p);
          camZ = lerp(10.4, 8.8, p);
          lookY = lerp(1.4, 2.25, p);
        }} else if (t < CUES.beat3_life) {{
          // Beat 2: Continuous 3/4 orbit/push toward Bathysphere cutaway
          const p = (t - (CUES.beat2_sphere + 0.40)) / Math.max(0.5, CUES.beat3_life - (CUES.beat2_sphere + 0.40));
          camX = lerp(5.2, 4.4, p);
          camY = lerp(3.5, 3.1, p);
          camZ = lerp(8.8, 7.8, p);
          lookY = 2.25;
        }} else if (t < CUES.beat3_life + 0.45) {{
          // Crane smoothly down under the sliced floor for Life Support bay (framed low so HUD sits above sphere!)
          const p = smoother((t - CUES.beat3_life) / 0.45);
          camX = lerp(4.4, 3.8, p);
          camY = lerp(3.1, 1.55, p);
          camZ = lerp(7.8, 7.8, p);
          lookY = lerp(2.25, 1.92, p);
        }} else if (t < CUES.beat4_geo) {{
          // Beat 3: Hold subtle glide under floor showing O2 cylinders & bubbling CO2 scrubbers
          const p = (t - (CUES.beat3_life + 0.45)) / Math.max(0.5, CUES.beat4_geo - (CUES.beat3_life + 0.45));
          camX = lerp(3.8, 3.2, p);
          camY = lerp(1.55, 1.65, p);
          camZ = lerp(7.8, 7.4, p);
          lookY = 1.92;
        }} else if (t < CUES.beat4_geo + 0.48) {{
          // Whip-orbit out to frame both volcanic vent & Bathysphere!
          const p = smoother((t - CUES.beat4_geo) / 0.48);
          camX = lerp(3.2, -3.2, p);
          camY = lerp(1.65, 4.1, p);
          camZ = lerp(7.4, 12.0, p);
          lookX = lerp(0.0, -1.25, p);
          lookY = lerp(1.92, 2.0, p);
        }} else if (t < CUES.beat5_cozy) {{
          // Beat 4: Slowly glide framing smoking vent + snapping armored cable + glowing warm Bathysphere!
          const p = (t - (CUES.beat4_geo + 0.48)) / Math.max(0.5, CUES.beat5_cozy - (CUES.beat4_geo + 0.48));
          const sp = smoother(p);
          camX = lerp(-3.2, -0.4, sp);
          camY = lerp(4.1, 3.5, sp);
          camZ = lerp(12.0, 11.4, sp);
          lookX = lerp(-1.25, -0.95, sp);
          lookY = lerp(2.0, 2.15, sp);
        }} else if (t < CUES.beat6_quiet) {{
          // Beat 5: Smooth push-in on cozy character with headphones & anglerfish outside dome
          const p = (t - CUES.beat5_cozy) / Math.max(0.5, CUES.beat6_quiet - CUES.beat5_cozy);
          camX = lerp(-0.4, 3.2, smoother(Math.min(1.0, p * 1.35)));
          camY = lerp(3.5, 2.65, p);
          camZ = lerp(11.4, 6.8, p);
          lookX = lerp(-0.95, 0.25, smoother(Math.min(1.0, p * 1.35)));
          lookY = lerp(2.15, 2.25, p);
        }} else {{
          // Beat 6: Frame character blank stare + right-edge anglerfish bonk + phone HUD cleanly!
          const p = smoother((t - CUES.beat6_quiet) / Math.max(0.5, CUES.duration - CUES.beat6_quiet));
          camX = lerp(3.2, 4.2, p);
          camY = lerp(2.65, 2.95, p);
          camZ = lerp(6.8, 7.6, p);
          lookX = lerp(0.25, 0.52, p);
          lookY = lerp(2.25, 2.38, p);
        }}

        // 8-frame impact camera shakes (Beat 1 crunch & Beat 6 anglerfish bonk!)
        let shakeX = 0, shakeY = 0;
        if (t >= CUES.beat1_crush && t <= CUES.beat1_crush + 0.27) {{
          const f = Math.round(t * 30);
          const env = 1.0 - (t - CUES.beat1_crush) / 0.27;
          shakeX = ((f % 2 === 0) ? 1 : -1) * 0.24 * env;
          shakeY = ((f % 3 === 0) ? 1 : -1) * 0.22 * env;
        }} else if (t >= CUES.beat6_bonk && t <= CUES.beat6_bonk + 0.27) {{
          const f = Math.round(t * 30);
          const env = 1.0 - (t - CUES.beat6_bonk) / 0.27;
          shakeX = ((f % 2 === 0) ? 1 : -1) * 0.20 * env;
          shakeY = ((f % 2 === 0) ? -1 : 1) * 0.24 * env;
        }}

        camera.position.set(camX + shakeX, camY + shakeY, camZ);
        camera.lookAt(lookX + shakeX * 0.45, lookY + shakeY * 0.45, lookZ);
        composer.render();
      }}

      window.addEventListener("hf-seek", (e) => renderAt(e.detail.time));
      renderAt(0);
      window.__sceneReady = true;
      if (window.__hfPendingSeek !== null) {{
        const pendingT = window.__hfPendingSeek;
        window.__hfPendingSeek = null;
        renderAt(pendingT);
      }}
    </script>
  </body>
</html>
"""


def sync_vendor_assets() -> None:
    """Copy canonical three.js r187 + gsap vendor files from Workspace/_shared/vendor/ into hf/assets/vendor/."""
    dst = HF_DIR / "assets" / "vendor"
    if SHARED_VENDOR_DIR.exists():
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SHARED_VENDOR_DIR, dst, dirs_exist_ok=True)


def build_lang(
    lang: str,
    scale: float = 1.0,
    localize_hud: bool = False,
    resolution: str = "720p",
    aspect: str = "9:16",
) -> None:
    COMP_DIR.mkdir(parents=True, exist_ok=True)
    sync_vendor_assets()
    cues, words = load_timing_for_lang(lang)
    groups = build_caption_groups(words, lang, cues["duration"])

    (COMP_DIR / "captions.html").write_text(
        make_captions_html(groups, lang, aspect=aspect),
        encoding="utf-8",
        newline="\n",
    )
    (HF_DIR / "index.html").write_text(
        make_index_html(
            lang,
            cues,
            scale=scale,
            localize_hud=localize_hud,
            resolution=resolution,
            aspect=aspect,
        ),
        encoding="utf-8",
        newline="\n",
    )
    (ROOT / f"caption_groups_{lang}.json").write_text(json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / f"cues_{lang}.json").write_text(json.dumps(cues, indent=2), encoding="utf-8")
    w_px, h_px = resolve_dimensions(resolution=resolution, aspect=aspect, scale=scale)
    print(
        f"[{lang}] Built HF project: {w_px}x{h_px} ({aspect} {resolution}), "
        f"duration={cues['duration']}s, scale={scale}, caption_groups={len(groups)}"
    )


def main():
    parser = argparse.ArgumentParser(description="Build HyperFrames composition for Mariana Bedroom.")
    parser.add_argument("--lang", choices=["en", "hi", "te"], required=True, help="Target language to build into hf/")
    parser.add_argument(
        "--resolution",
        choices=["720p", "1080p"],
        default="720p",
        help="Target output resolution preset (default 720p)",
    )
    parser.add_argument(
        "--aspect",
        choices=["9:16", "16:9"],
        default="9:16",
        help="Target aspect ratio preset (default 9:16 Shorts/Reels)",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=1.0,
        help="Legacy canvas resolution scale when using 720p + 9:16 (default 1.0 = 720x1280; 1.5 = 1080x1920)",
    )
    parser.add_argument(
        "--localize-hud",
        action="store_true",
        help="Opt-in: localize HUD callout badges to target language script (default keeps English callouts)",
    )
    args = parser.parse_args()
    build_lang(
        args.lang,
        scale=args.scale,
        localize_hud=args.localize_hud,
        resolution=args.resolution,
        aspect=args.aspect,
    )


if __name__ == "__main__":
    main()
