import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE_DIR = ROOT.parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.paths import SHARED_VENDOR_DIR  # noqa: E402

HF_DIR = ROOT / "hf"
COMP_DIR = HF_DIR / "compositions"
WORDS_JSON = ROOT / "voice" / "words.json"
if (SHARED_VENDOR_DIR / "three" / "build").exists():
    vdst = HF_DIR / "assets" / "vendor"
    vdst.mkdir(parents=True, exist_ok=True)
    for fn in ("three.core.js", "three.module.js"):
        shutil.copy2(SHARED_VENDOR_DIR / "three" / "build" / fn, vdst / fn)


def build_caption_groups(words):
    """Group into crisp 1-2 word Style A lowercase chunks (~233-267 ms min hold, >= 4.2s / 5s density)."""
    groups = []
    i = 0
    while i < len(words):
        w1 = words[i]
        txt1 = w1["text"].strip()
        if i + 1 < len(words):
            w2 = words[i + 1]
            txt2 = w2["text"].strip()
            combined = f"{txt1} {txt2}"
            dur2 = w2["end"] - w1["start"]
            if len(combined) <= 15 and dur2 <= 0.62 and len(txt1.split()) + len(txt2.split()) <= 3:
                groups.append({"text": combined.lower(), "start": w1["start"], "end": w2["end"]})
                i += 2
                continue
        groups.append({"text": txt1.lower(), "start": w1["start"], "end": w1["end"]})
        i += 1

    # Snap seamlessly up to next word or pad short holds to ~233-267 ms median
    for idx, g in enumerate(groups):
        if idx + 1 < len(groups):
            gap = groups[idx + 1]["start"] - g["end"]
            if gap <= 0.35:
                g["end"] = max(g["end"], groups[idx + 1]["start"] - 0.012)
            else:
                g["end"] = min(groups[idx + 1]["start"] - 0.02, max(g["end"], g["start"] + 0.34))
        else:
            g["end"] = max(g["end"], g["start"] + 0.42)

        if (g["end"] - g["start"]) < 0.24:
            cap = (groups[idx + 1]["start"] - 0.01) if idx + 1 < len(groups) else 29.85
            g["end"] = min(cap, g["start"] + 0.24)
        g["start"] = round(g["start"], 3)
        g["end"] = round(g["end"], 3)
    return groups


def make_captions_html(groups):
    clips_html = []
    js_tweens = []
    for idx, g in enumerate(groups):
        cid = f"cap_{idx:03d}"
        s = g["start"]
        e = g["end"]
        d = round(max(0.18, e - s), 3)
        fsize = 44 if len(g["text"]) <= 12 else 39
        clips_html.append(
            f'    <div id="{cid}" class="clip cap-group" data-start="{s}" data-duration="{d}" data-layout-allow-safe-zone>\n'
            f'      <span id="{cid}_txt" class="cap-text" style="font-size:{fsize}px">{g["text"]}</span>\n'
            f'    </div>'
        )
        js_tweens.append(
            f'    tl.fromTo("#{cid}_txt", {{ scale: 0.84, opacity: 0 }}, {{ scale: 1.07, opacity: 1, duration: 0.033, ease: "power2.out" }}, {s});\n'
            f'    tl.to("#{cid}_txt", {{ scale: 1.0, duration: 0.033, ease: "power2.inOut" }}, {round(s + 0.033, 4)});\n'
            f'    tl.set("#{cid}_txt", {{ opacity: 0, visibility: "hidden" }}, {e});'
        )

    clips_block = "\n".join(clips_html)
    tweens_block = "\n".join(js_tweens)

    return f"""<template>
  <style>
    #root {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      overflow: visible;
      font-family: "Montserrat", "Inter", sans-serif;
    }}
    .cap-group {{
      position: absolute;
      left: 0;
      width: 100%;
      bottom: 31.5%;
      transform: translateY(50%);
      display: flex;
      justify-content: center;
      align-items: center;
      text-align: center;
      padding: 0 48px;
      overflow: visible;
    }}
    .cap-text {{
      display: inline-block;
      font-weight: 900;
      line-height: 1.08;
      color: #ffffff;
      letter-spacing: -0.02em;
      paint-order: stroke fill;
      -webkit-text-stroke: 9px #0b0a0c;
      text-shadow:
        0 4px 0 #0b0a0c,
        0 7px 14px rgba(0, 0, 0, 0.55);
      white-space: nowrap;
    }}
  </style>
  <div id="root" data-composition-id="captions" data-width="720" data-height="1280">
{clips_block}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{tweens_block}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""


def make_index_html():
    return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=720, height=1280" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body {
        width: 720px;
        height: 1280px;
        overflow: hidden;
        background: #6c8496;
        font-family: "Montserrat", "Inter", sans-serif;
      }
      #root {
        position: relative;
        width: 720px;
        height: 1280px;
        overflow: hidden;
      }
      #scene3d {
        position: absolute;
        inset: 0;
        width: 720px;
        height: 1280px;
        display: block;
        z-index: 1;
      }
      #hud-layer {
        position: absolute;
        inset: 0;
        z-index: 5;
        pointer-events: none;
      }
      .speed-pill {
        position: absolute;
        top: 92px;
        left: 50%;
        width: 112px;
        margin-left: -56px;
        height: 46px;
        border-radius: 23px;
        background: rgba(18, 22, 28, 0.80);
        border: 3px solid #0b0a0c;
        display: flex;
        align-items: center;
        justify-content: center;
        color: #ffffff;
        font-weight: 900;
        font-size: 24px;
        letter-spacing: 2px;
        box-shadow: 0 4px 0 #0b0a0c;
      }
      .callout-wrap {
        position: absolute;
        left: 0;
        width: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
      }
      .callout-big {
        display: inline-block;
        font-family: "Archivo Black", "Montserrat", sans-serif;
        font-weight: 900;
        font-size: 56px;
        line-height: 1.02;
        color: #fbbf24;
        paint-order: stroke fill;
        -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c, 0 10px 18px rgba(0, 0, 0, 0.45);
        letter-spacing: 0.02em;
      }
      .callout-sub {
        display: inline-block;
        margin-top: 4px;
        font-family: "Montserrat", sans-serif;
        font-weight: 900;
        font-size: 28px;
        color: #ffffff;
        paint-order: stroke fill;
        -webkit-text-stroke: 6px #0b0a0c;
        text-shadow: 0 3px 0 #0b0a0c;
      }
      .callout-cyan { color: #38bdf8; }
      .callout-red { color: #ef4444; font-size: 62px; }
      #pip-uplift {
        position: absolute;
        top: 204px;
        right: 92px;
        width: 236px;
        height: 224px;
        border-radius: 18px;
        background: #d9ebf7;
        border: 4px solid #0b0a0c;
        box-shadow: 0 8px 0 #0b0a0c, 0 14px 24px rgba(0, 0, 0, 0.35);
        overflow: hidden;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: space-between;
        padding: 12px 10px 10px;
      }
      .pip-title {
        font-weight: 900;
        font-size: 22px;
        color: #fbbf24;
        paint-order: stroke fill;
        -webkit-text-stroke: 5px #0b0a0c;
      }
      #alert-bang {
        position: absolute;
        top: 290px;
        left: 50%;
        width: 80px;
        margin-left: -40px;
        text-align: center;
        font-family: "Archivo Black", sans-serif;
        font-size: 76px;
        font-weight: 900;
        color: #ef4444;
        paint-order: stroke fill;
        -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c;
      }
      #captions-host {
        position: absolute;
        inset: 0;
        z-index: 10;
      }
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="30"
      data-fps="30"
      data-width="720"
      data-height="1280"
    >
      <canvas id="scene3d" width="720" height="1280" data-layout-allow-overflow></canvas>

      <div id="hud-layer">
        <!-- CAT 5 / 165 MPH Hero Callout (0.78 - 4.90s) -->
        <div id="badge-cat5" class="clip callout-wrap" style="top:204px;" data-start="0.78" data-duration="4.12" data-track-index="1">
          <div id="badge-cat5-inner">
            <div><span class="callout-big">CAT 5</span></div>
            <div><span class="callout-sub">165 MPH WINDS</span></div>
          </div>
        </div>

        <!-- PiP Uplift Diagram Card (9.45 - 11.80s) -->
        <div id="pip-uplift" class="clip" data-start="9.45" data-duration="2.35" data-track-index="1">
          <svg width="210" height="145" viewBox="0 0 210 145" xmlns="http://www.w3.org/2000/svg">
            <rect x="35" y="42" width="140" height="62" rx="4" fill="#b94938" stroke="#0b0a0c" stroke-width="5"/>
            <line x1="55" y1="45" x2="55" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="75" y1="45" x2="75" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="95" y1="45" x2="95" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="115" y1="45" x2="115" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="135" y1="45" x2="135" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="155" y1="45" x2="155" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M62 136 L62 114 L52 114 L67 96 L82 114 L72 114 L72 136 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M138 136 L138 114 L128 114 L143 96 L158 114 L148 114 L148 136 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M22 30 L70 30" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
            <path d="M140 24 L192 24" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          </svg>
          <div class="pip-title">GIANT SAIL</div>
        </div>

        <!-- Red ! Alert on Flip (10.52 - 11.80s) -->
        <div id="alert-bang" class="clip" data-start="10.52" data-duration="1.28" data-track-index="2">
          <span id="alert-bang-inner" style="display:inline-block;">!</span>
        </div>

        <!-- << Rewind Badge (11.98 - 12.35s) -->
        <div id="badge-rew" class="clip speed-pill" data-start="11.98" data-duration="0.37" data-track-index="1" data-layout-allow-safe-zone>
          <span id="badge-rew-inner">&lt;&lt;</span>
        </div>

        <!-- >> Speed-Up Montage #1 (12.36 - 15.70s) -->
        <div id="badge-ff1" class="clip speed-pill" data-start="12.36" data-duration="3.34" data-track-index="1" data-layout-allow-safe-zone>
          <span id="badge-ff1-inner">&gt;&gt;</span>
        </div>

        <!-- WIND ANCHORING Callout (15.78 - 17.00s) -->
        <div id="badge-anchor" class="clip callout-wrap" style="top:204px;" data-start="15.78" data-duration="1.22" data-track-index="1">
          <div id="badge-anchor-inner">
            <div><span class="callout-big">WIND</span></div>
            <div><span class="callout-big">ANCHORING</span></div>
          </div>
        </div>

        <!-- >> Speed-Up Montage #2 (19.00 - 23.50s) -->
        <div id="badge-ff2" class="clip speed-pill" data-start="19.00" data-duration="4.50" data-track-index="1" data-layout-allow-safe-zone>
          <span id="badge-ff2-inner">&gt;&gt;</span>
        </div>

        <!-- WATERTIGHT HATCH Callout (19.25 - 20.65s) -->
        <div id="badge-hatch" class="clip callout-wrap" style="top:204px;" data-start="19.25" data-duration="1.40" data-track-index="2">
          <div id="badge-hatch-inner">
            <div><span class="callout-big callout-cyan" style="font-size:44px;">WATERTIGHT</span></div>
            <div><span class="callout-big callout-cyan" style="font-size:44px;">HATCH</span></div>
          </div>
        </div>

        <!-- SNORKEL VENT Callout (20.80 - 21.95s) -->
        <div id="badge-snorkel" class="clip callout-wrap" style="top:204px;" data-start="20.80" data-duration="1.15" data-track-index="2">
          <div id="badge-snorkel-inner">
            <div><span class="callout-big" style="font-size:46px;">SNORKEL VENT</span></div>
          </div>
        </div>

        <!-- STACKED IN! Callback Twist (27.75 - 30.00s) -->
        <div id="badge-twist" class="clip callout-wrap" style="top:204px;" data-start="27.75" data-duration="2.25" data-track-index="1">
          <div id="badge-twist-inner">
            <div><span class="callout-big callout-red">STACKED IN!</span></div>
          </div>
        </div>
      </div>

      <!-- Captions Sub-Composition -->
      <div
        id="captions-host"
        data-composition-id="captions"
        data-composition-src="compositions/captions.html"
        data-start="0"
        data-duration="30"
        data-track-index="3"
        data-track-kind="captions"
        data-width="720"
        data-height="1280"
      ></div>
    </div>

    <script>
      const tl = gsap.timeline({ paused: true });

      function popBadge(id, t0, dur) {
        const inner = id + "-inner";
        const t1 = t0 + dur;
        tl.fromTo(inner, { scale: 0.4, opacity: 0 }, { scale: 1.08, opacity: 1, duration: 0.10, ease: "power2.out" }, t0);
        tl.to(inner, { scale: 1.0, duration: 0.06, ease: "power2.inOut" }, t0 + 0.10);
        tl.to(inner, { scale: 0.65, opacity: 0, duration: 0.10, ease: "power2.in" }, t1 - 0.10);
      }

      popBadge("#badge-cat5", 0.78, 4.12);

      tl.fromTo("#pip-uplift", { scale: 0.1, opacity: 0 }, { scale: 1.0, opacity: 1, duration: 0.133, ease: "power2.out" }, 9.45);
      tl.to("#pip-uplift", { scale: 0.1, opacity: 0, duration: 0.10, ease: "power2.in" }, 11.70);

      popBadge("#alert-bang", 10.52, 1.28);

      tl.fromTo("#badge-rew-inner", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 11.98);
      tl.fromTo("#badge-ff1-inner", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 12.36);
      tl.to("#badge-ff1-inner", { opacity: 0, duration: 0.06 }, 15.64);

      popBadge("#badge-anchor", 15.78, 1.22);

      tl.fromTo("#badge-ff2-inner", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 19.00);
      tl.to("#badge-ff2-inner", { opacity: 0, duration: 0.06 }, 23.44);

      popBadge("#badge-hatch", 19.25, 1.40);
      popBadge("#badge-snorkel", 20.80, 1.15);
      popBadge("#badge-twist", 27.75, 2.25);

      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>

    <script type="module">
      import * as THREE from "./assets/vendor/three.module.js";

      const canvas = document.getElementById("scene3d");
      const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
      renderer.setPixelRatio(window.devicePixelRatio || 1);
      renderer.setSize(720, 1280, false);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.06;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x6c8496);
      scene.fog = new THREE.Fog(0x748b9c, 22, 85);

      const camera = new THREE.PerspectiveCamera(42, 720 / 1280, 0.25, 140);

      // 3-step cel gradient map
      const gradData = new Uint8Array([94, 94, 94, 255, 192, 192, 192, 255, 255, 255, 255, 255]);
      const toonGrad = new THREE.DataTexture(gradData, 3, 1, THREE.RGBAFormat);
      toonGrad.minFilter = THREE.NearestFilter;
      toonGrad.magFilter = THREE.NearestFilter;
      toonGrad.needsUpdate = true;

      // -----------------------------------------------------------
      // Procedural CanvasTextures (lightweight 2D -> GPU textures)
      // -----------------------------------------------------------
      function makeSteelTex(baseHex, ribHex, codeText) {
        const c = document.createElement("canvas");
        c.width = 512;
        c.height = 256;
        const ctx = c.getContext("2d");
        ctx.fillStyle = baseHex;
        ctx.fillRect(0, 0, 512, 256);
        // Subtle vertical corrugation shading & edge grime
        for (let x = 0; x < 512; x += 28) {
          ctx.fillStyle = ribHex;
          ctx.fillRect(x, 0, 11, 256);
          ctx.fillStyle = "rgba(255,255,255,0.08)";
          ctx.fillRect(x + 11, 0, 4, 256);
        }
        // Subtle weathering scratches
        ctx.strokeStyle = "rgba(255, 245, 230, 0.14)";
        ctx.lineWidth = 2;
        for (let i = 0; i < 24; i++) {
          const sx = ((i * 97) % 470) + 18;
          const sy = ((i * 53) % 210) + 20;
          ctx.beginPath();
          ctx.moveTo(sx, sy);
          ctx.lineTo(sx + 18 + (i % 4) * 6, sy + ((i % 3) - 1) * 4);
          ctx.stroke();
        }
        // Top/bottom grime strip
        const g = ctx.createLinearGradient(0, 200, 0, 256);
        g.addColorStop(0, "rgba(0,0,0,0)");
        g.addColorStop(1, "rgba(18,14,12,0.28)");
        ctx.fillStyle = g;
        ctx.fillRect(0, 200, 512, 56);
        // White cargo stencil label
        if (codeText) {
          ctx.fillStyle = "rgba(248, 250, 252, 0.85)";
          ctx.font = "bold 20px monospace";
          ctx.fillText(codeText, 315, 42);
          ctx.strokeStyle = "rgba(248, 250, 252, 0.55)";
          ctx.strokeRect(306, 20, 178, 32);
        }
        const tex = new THREE.CanvasTexture(c);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }

      function makePadTex() {
        const c = document.createElement("canvas");
        c.width = 256;
        c.height = 256;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#8d959b";
        ctx.fillRect(0, 0, 256, 256);
        for (let i = 0; i < 420; i++) {
          const x = (i * 73) % 256;
          const y = (i * 139) % 256;
          ctx.fillStyle = i % 2 === 0 ? "rgba(255,255,255,0.10)" : "rgba(20,25,30,0.12)";
          ctx.fillRect(x, y, 3, 3);
        }
        ctx.strokeStyle = "rgba(35,40,45,0.25)";
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.moveTo(128, 0); ctx.lineTo(128, 256);
        ctx.moveTo(0, 128); ctx.lineTo(256, 128);
        ctx.stroke();
        const tex = new THREE.CanvasTexture(c);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }

      function makeSoilTex() {
        const c = document.createElement("canvas");
        c.width = 512;
        c.height = 256;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#623d27";
        ctx.fillRect(0, 0, 512, 256);
        // Strata bands
        ctx.fillStyle = "#774d33";
        ctx.fillRect(0, 0, 512, 42);
        ctx.fillStyle = "#482a1a";
        ctx.fillRect(0, 148, 512, 108);
        // Embedded rebar & rock flecks
        ctx.strokeStyle = "rgba(130,140,148,0.45)";
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.moveTo(0, 56); ctx.lineTo(512, 62); ctx.stroke();
        for (let i = 0; i < 240; i++) {
          const x = (i * 89) % 512;
          const y = (i * 47) % 245;
          ctx.fillStyle = i % 3 === 0 ? "#8d7968" : "#3a2113";
          ctx.beginPath();
          ctx.arc(x, y, 2 + (i % 5), 0, Math.PI * 2);
          ctx.fill();
        }
        const tex = new THREE.CanvasTexture(c);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }

      function makeWaterTex() {
        const c = document.createElement("canvas");
        c.width = 256;
        c.height = 256;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#266272";
        ctx.fillRect(0, 0, 256, 256);
        ctx.strokeStyle = "rgba(235, 248, 255, 0.55)";
        ctx.lineWidth = 4;
        for (let y = 16; y < 256; y += 34) {
          ctx.beginPath();
          for (let x = 0; x <= 256; x += 16) {
            const dy = Math.sin((x / 256) * Math.PI * 4 + y) * 5;
            if (x === 0) ctx.moveTo(x, y + dy);
            else ctx.lineTo(x, y + dy);
          }
          ctx.stroke();
        }
        const tex = new THREE.CanvasTexture(c);
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(6, 5);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }

      function makeAsphaltTex() {
        const c = document.createElement("canvas");
        c.width = 256;
        c.height = 256;
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#3c434a";
        ctx.fillRect(0, 0, 256, 256);
        for (let i = 0; i < 500; i++) {
          ctx.fillStyle = i % 2 ? "rgba(255,255,255,0.05)" : "rgba(0,0,0,0.09)";
          ctx.fillRect((i * 61) % 256, (i * 113) % 256, 2, 2);
        }
        // Subtle hazard stripe edge
        ctx.fillStyle = "rgba(234, 179, 8, 0.45)";
        for (let x = 0; x < 256; x += 32) {
          ctx.fillRect(x, 232, 18, 8);
        }
        const tex = new THREE.CanvasTexture(c);
        tex.wrapS = THREE.RepeatWrapping;
        tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(8, 8);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }

      const redSteelTex = makeSteelTex("#bc4a38", "#943325", null);
      const blueSteelTex = makeSteelTex("#2867ad", "#1c4a7d", null);
      const padTex = makePadTex();
      const soilTex = makeSoilTex();
      const waterTex = makeWaterTex();
      const asphaltTex = makeAsphaltTex();

      function celMat(hex, opts = {}) {
        return new THREE.MeshToonMaterial({
          color: hex,
          gradientMap: toonGrad,
          ...opts,
        });
      }

      function addOutline(mesh, scale = 1.032) {
        const mat = new THREE.MeshBasicMaterial({ color: 0x0b0a0c, side: THREE.BackSide });
        const outline = new THREE.Mesh(mesh.geometry, mat);
        outline.scale.setScalar(scale);
        outline.castShadow = false;
        outline.receiveShadow = false;
        mesh.add(outline);
        return outline;
      }

      function addWorldMesh(parent, geo, mat, pos, outScale = 1.03, cast = true, recv = true) {
        const m = new THREE.Mesh(geo, mat);
        m.position.set(...pos);
        m.castShadow = cast;
        m.receiveShadow = recv;
        if (outScale > 1.0) addOutline(m, outScale);
        parent.add(m);
        return m;
      }

      // -----------------------------------------------------------
      // Grounded Lighting + Rim Light + PCFSoftShadowMap
      // -----------------------------------------------------------
      const hemi = new THREE.HemisphereLight(0xaec2cf, 0x4b573b, 0.92);
      scene.add(hemi);

      const sun = new THREE.DirectionalLight(0xdfefff, 1.32);
      sun.position.set(11, 18, 12);
      sun.castShadow = true;
      sun.shadow.mapSize.set(1024, 1024);
      sun.shadow.camera.near = 2;
      sun.shadow.camera.far = 48;
      sun.shadow.camera.left = -12;
      sun.shadow.camera.right = 12;
      sun.shadow.camera.top = 12;
      sun.shadow.camera.bottom = -12;
      sun.shadow.bias = -0.0012;
      scene.add(sun);

      // Subtle cool rim directional light catching container top bevels
      const rimLight = new THREE.DirectionalLight(0x8ec5fc, 0.65);
      rimLight.position.set(-10, 9, -12);
      scene.add(rimLight);

      // Brief lightning flash light
      const lightningLight = new THREE.DirectionalLight(0xdbeafe, 0.0);
      lightningLight.position.set(-14, 14, -18);
      scene.add(lightningLight);

      // -----------------------------------------------------------
      // Layered Port Yard Environment, Crane, Distant Stacks & Clouds
      // -----------------------------------------------------------
      const groundGroup = new THREE.Group();
      scene.add(groundGroup);

      // Grass/yard island & port asphalt surround (front slice aligned at z = +1.10)
      const asphaltMat = celMat(0xffffff, { map: asphaltTex });
      const asphalt = new THREE.Mesh(new THREE.BoxGeometry(84, 0.4, 53), asphaltMat);
      asphalt.position.set(0, -0.22, -25.4);
      asphalt.receiveShadow = true;
      groundGroup.add(asphalt);

      const grassLawn = new THREE.Mesh(new THREE.BoxGeometry(16, 0.42, 10), celMat(0x6d8442));
      grassLawn.position.set(0, -0.20, -3.9);
      grassLawn.receiveShadow = true;
      groundGroup.add(grassLawn);

      // Foreground asphalt apron (hidden cleanly during Beat 3 earth cutaway slice!)
      const fgAsphalt = new THREE.Mesh(new THREE.BoxGeometry(84, 0.4, 28), asphaltMat);
      fgAsphalt.position.set(0, -0.22, 15.1);
      fgAsphalt.receiveShadow = true;
      groundGroup.add(fgAsphalt);

      // Concrete pad with speckled CanvasTexture + contact shadow base
      const padMat = celMat(0xffffff, { map: padTex });
      const pad = addWorldMesh(groundGroup, new THREE.BoxGeometry(8.2, 0.16, 4.2), padMat, [0, 0.08, 0], 1.018, false, true);

      // Grounded contact shadow plate right on pad under Container #1
      const c1Contact = new THREE.Mesh(
        new THREE.PlaneGeometry(6.7, 3.0),
        new THREE.MeshBasicMaterial({ color: 0x0b0a0c, transparent: true, opacity: 0.28 })
      );
      c1Contact.rotation.x = -Math.PI / 2;
      c1Contact.position.set(0, 0.165, 0);
      groundGroup.add(c1Contact);

      // Distant low-contrast stacked containers across port yard
      const distGroup = new THREE.Group();
      scene.add(distGroup);
      const distCols = [0x6e7f8a, 0x7d655f, 0x5c7285, 0x7d7a64];
      const stacks = [
        [-18, -22, 2], [-18, -26, 1], [-11, -26, 2],
        [14, -24, 2], [21, -24, 3], [21, -28, 1]
      ];
      stacks.forEach(([sx, sz, h], idx) => {
        for (let lv = 0; lv < h; lv++) {
          const box = new THREE.Mesh(
            new THREE.BoxGeometry(5.6, 2.3, 2.3),
            celMat(distCols[(idx + lv) % distCols.length])
          );
          box.position.set(sx, 1.15 + lv * 2.35, sz);
          addOutline(box, 1.02);
          distGroup.add(box);
        }
      });

      // Tall harbor crane silhouette in background left
      const craneGroup = new THREE.Group();
      craneGroup.position.set(-16, 0, -34);
      scene.add(craneGroup);
      const craneMat = celMat(0x4f5d68);
      for (const cx of [-1.4, 1.4]) {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.55, 16, 0.55), craneMat);
        leg.position.set(cx, 8, 0);
        craneGroup.add(leg);
      }
      const boom = new THREE.Mesh(new THREE.BoxGeometry(16, 0.7, 0.8), craneMat);
      boom.position.set(4.8, 15.2, 0);
      boom.rotation.z = 0.08;
      craneGroup.add(boom);
      const cable = new THREE.Mesh(new THREE.BoxGeometry(0.08, 6.2, 0.08), craneMat);
      cable.position.set(10.8, 12.2, 0);
      craneGroup.add(cable);

      // Swaying stylized pine trees (positioned well clear on flanks)
      const pineGroups = [];
      const pineCoords = [[-13.5, -10.5], [-10.5, -14.5], [13.5, -10.5], [11.2, -15.5], [-15.2, -4.5], [14.8, -5.0]];
      pineCoords.forEach(([px, pz], idx) => {
        const pg = new THREE.Group();
        pg.position.set(px, 0, pz);
        const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.26, 1.6, 7), celMat(0x5b3c27));
        trunk.position.y = 0.8;
        addOutline(trunk, 1.07);
        pg.add(trunk);
        for (let tier = 0; tier < 3; tier++) {
          const cone = new THREE.Mesh(
            new THREE.ConeGeometry(1.35 - tier * 0.28, 1.8 - tier * 0.15, 7),
            celMat(tier === 2 ? 0x5f8c46 : 0x4a7337)
          );
          cone.position.y = 1.9 + tier * 1.05;
          addOutline(cone, 1.045);
          pg.add(cone);
        }
        scene.add(pg);
        pineGroups.push({ group: pg, phase: idx * 1.1 });
      });

      // Layered storm clouds + brief horizon lightning bolt
      const cloudGroup = new THREE.Group();
      scene.add(cloudGroup);
      const cloudMat = celMat(0x4b5b67, { transparent: true, opacity: 0.92 });
      const clouds = [];
      for (let i = 0; i < 8; i++) {
        const cg = new THREE.Group();
        const x0 = -28 + i * 8.2;
        const y0 = 10.5 + (i % 3) * 1.6;
        const z0 = -28 - (i % 2) * 8;
        for (let b = 0; b < 3; b++) {
          const puff = new THREE.Mesh(new THREE.DodecahedronGeometry(2.6 - b * 0.45, 1), cloudMat);
          puff.position.set((b - 1) * 1.9, (b === 1 ? 0.6 : 0), 0);
          puff.scale.set(1.4, 0.65, 0.8);
          cg.add(puff);
        }
        cg.position.set(x0, y0, z0);
        cloudGroup.add(cg);
        clouds.push({ group: cg, x0, y0, z0, spd: 0.55 + (i % 3) * 0.2 });
      }

      const boltMat = new THREE.MeshBasicMaterial({ color: 0xe0f2fe, transparent: true, opacity: 0.0 });
      const boltGroup = new THREE.Group();
      boltGroup.position.set(-12, 6, -30);
      const b1 = new THREE.Mesh(new THREE.BoxGeometry(0.22, 4.5, 0.1), boltMat);
      b1.position.set(0, 2.2, 0); b1.rotation.z = -0.25;
      const b2 = new THREE.Mesh(new THREE.BoxGeometry(0.18, 3.8, 0.1), boltMat);
      b2.position.set(0.7, -0.4, 0); b2.rotation.z = 0.22;
      boltGroup.add(b1, b2);
      scene.add(boltGroup);

      // -----------------------------------------------------------
      // Underground Soil Cutaway (multi-layer CanvasTexture + rebar + pebbles)
      // -----------------------------------------------------------
      const earthGroup = new THREE.Group();
      scene.add(earthGroup);
      const soilMat = celMat(0xffffff, { map: soilTex });
      const soilBlock = new THREE.Mesh(new THREE.BoxGeometry(16.0, 4.6, 5.0), soilMat);
      soilBlock.position.set(0, -2.55, -1.35); // front face at z = +1.15
      soilBlock.receiveShadow = true;
      earthGroup.add(soilBlock);

      // Exposed rebar sticks protruding along soil cutaway face
      const rebarMat = celMat(0x7c868e);
      for (const rx of [-5.2, -1.8, 2.4, 5.4]) {
        const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.55, 6), rebarMat);
        rod.rotation.x = Math.PI / 2;
        rod.position.set(rx, -1.15, 1.32);
        earthGroup.add(rod);
      }
      const pebbleMat = celMat(0x9b8672);
      for (let i = 0; i < 20; i++) {
        const s = ((i * 73) % 19) / 19;
        const p = new THREE.Mesh(new THREE.DodecahedronGeometry(0.10 + s * 0.10, 0), pebbleMat);
        p.position.set(-6.8 + ((i * 1.43) % 13.6), -0.75 - ((i * 0.67) % 3.1), 1.18);
        addOutline(p, 1.16);
        earthGroup.add(p);
      }

      // -----------------------------------------------------------
      // Container #1: TRUE 3D SLICED CUTAWAY SHELL (No Ghost Alpha!)
      // -----------------------------------------------------------
      const c1Pivot = new THREE.Group();
      c1Pivot.position.set(0, 0.16, 0);
      scene.add(c1Pivot);

      const c1ColorMat = celMat(0xffffff, { map: redSteelTex });
      const c1TrimMat = celMat(0x882c20);
      const c1InnerMat = celMat(0x9a4b38, { emissive: 0xff9a2e, emissiveIntensity: 0.0 });
      const cutEdgeMat = celMat(0xdce2e8); // Visible thick sliced steel cross-section ONLY while open!
      const cornerMat = celMat(0x474f57);

      // Permanent Shell: Floor, Back wall, Left & Right walls, Roof, Rear cargo door details
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(6.2, 0.14, 2.55), c1TrimMat, [0, 0.07, 0], 1.02);
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(6.2, 2.44, 0.14), c1ColorMat, [0, 1.32, -1.20], 1.02);
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.14, 2.44, 2.55), c1ColorMat, [-3.03, 1.32, 0], 1.02);
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.14, 2.44, 2.55), c1ColorMat, [3.03, 1.32, 0], 1.02);
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(6.28, 0.16, 2.62), c1TrimMat, [0, 2.54, 0], 1.02);

      // Corner ISO castings (all 8 corners)
      for (const sx of [-3.02, 3.02]) {
        for (const sy of [0.10, 2.52]) {
          for (const sz of [-1.22, 1.22]) {
            addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.24, 0.24, 0.24), cornerMat, [sx, sy, sz], 1.08);
          }
        }
      }
      // Cargo lock bars on right (+X) 3/4 side wall so angled side face reads rich!
      for (const bz of [-0.55, 0.55]) {
        addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.08, 2.24, 0.08), cornerMat, [3.12, 1.32, bz], 1.12);
      }

      // Interior Structural Corrugated Ribs & Warm Inner Liner (ceiling + back + inner floor)
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(5.9, 0.05, 2.24), c1InnerMat, [0, 0.16, 0], 1.0, false, true);
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(5.9, 2.26, 0.05), c1InnerMat, [0, 1.30, -1.11], 1.0, false, true);
      for (let rx = -2.6; rx <= 2.6; rx += 0.58) {
        addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.10, 2.30, 0.08), c1InnerMat, [rx, 1.32, -1.07], 1.04, false, true);
        addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.10, 0.08, 2.24), c1InnerMat, [rx, 2.42, 0], 1.04, false, true);
      }

      // Permanent Front Frame around cutaway opening (cutout: x = -0.95..+2.70, y = 0.22..2.36)
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(2.15, 2.44, 0.14), c1ColorMat, [-2.02, 1.32, 1.20], 1.025); // Front-left bulkhead bay (for hatch)
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(0.38, 2.44, 0.14), c1ColorMat, [2.91, 1.32, 1.20], 1.04); // Right corner pier
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(3.70, 0.22, 0.14), c1TrimMat, [0.88, 2.40, 1.20], 1.03); // Top header beam
      addWorldMesh(c1Pivot, new THREE.BoxGeometry(3.70, 0.20, 0.14), c1TrimMat, [0.88, 0.18, 1.20], 1.03); // Bottom sill beam

      // Visible thick SLICED STEEL CROSS-SECTION rim (shown strictly when cutaway slices open!)
      const cutRimGroup = new THREE.Group();
      c1Pivot.add(cutRimGroup);
      addWorldMesh(cutRimGroup, new THREE.BoxGeometry(0.10, 2.04, 0.19), cutEdgeMat, [-0.94, 1.29, 1.20], 1.06, false, false);
      addWorldMesh(cutRimGroup, new THREE.BoxGeometry(0.10, 2.04, 0.19), cutEdgeMat, [2.71, 1.29, 1.20], 1.06, false, false);
      addWorldMesh(cutRimGroup, new THREE.BoxGeometry(3.70, 0.08, 0.19), cutEdgeMat, [0.88, 2.30, 1.20], 1.04, false, false);
      addWorldMesh(cutRimGroup, new THREE.BoxGeometry(3.70, 0.08, 0.19), cutEdgeMat, [0.88, 0.28, 1.20], 1.04, false, false);

      // Sliding/Retractable Front Cutaway Wall Slab (solid red steel when closed; slices cleanly open on cutaway!)
      const frontCutPanel = new THREE.Group();
      frontCutPanel.position.set(0.88, 1.29, 1.20);
      c1Pivot.add(frontCutPanel);
      addWorldMesh(frontCutPanel, new THREE.BoxGeometry(3.62, 2.02, 0.13), c1ColorMat, [0, 0, 0], 1.022);
      for (let fx = -1.5; fx <= 1.5; fx += 0.36) {
        addWorldMesh(frontCutPanel, new THREE.BoxGeometry(0.12, 1.94, 0.19), c1TrimMat, [fx, 0, 0], 1.04);
      }

      // -----------------------------------------------------------
      // Warm Interior Scene (Cot, Crates, Water Jugs, #FFB347 LED, Stylized Character)
      // -----------------------------------------------------------
      const interiorGroup = new THREE.Group();
      c1Pivot.add(interiorGroup);

      // Warm overhead LED strip + PointLight (#FFB347) contrasting cold #6C8496 storm
      const ledStrip = new THREE.Mesh(
        new THREE.BoxGeometry(3.1, 0.08, 0.16),
        new THREE.MeshBasicMaterial({ color: 0xffd27a })
      );
      ledStrip.position.set(0.85, 2.33, 0);
      interiorGroup.add(ledStrip);

      const intLight = new THREE.PointLight(0xffb347, 3.6, 9.5, 1.3);
      intLight.position.set(0.85, 2.05, 0.2);
      interiorGroup.add(intLight);

      // Sleeping Cot (right-back interior)
      addWorldMesh(interiorGroup, new THREE.BoxGeometry(1.75, 0.14, 0.85), celMat(0x5b646d), [1.72, 0.56, -0.58], 1.03); // frame
      for (const lx of [0.95, 2.48]) {
        for (const lz of [-0.92, -0.22]) {
          addWorldMesh(interiorGroup, new THREE.BoxGeometry(0.08, 0.42, 0.08), celMat(0x40464e), [lx, 0.32, lz], 1.08);
        }
      }
      addWorldMesh(interiorGroup, new THREE.BoxGeometry(1.66, 0.16, 0.78), celMat(0x3a6e8c), [1.72, 0.70, -0.58], 1.03); // mattress
      addWorldMesh(interiorGroup, new THREE.BoxGeometry(0.36, 0.12, 0.54), celMat(0xf1f5f9), [2.32, 0.82, -0.58], 1.06); // pillow

      // Stacked Supply Crates (center/right front-floor)
      addWorldMesh(interiorGroup, new THREE.BoxGeometry(0.78, 0.54, 0.68), celMat(0xe67e22), [-0.30, 0.42, -0.45], 1.05);
      addWorldMesh(interiorGroup, new THREE.BoxGeometry(0.68, 0.46, 0.58), celMat(0xd35400), [-0.32, 0.92, -0.46], 1.05);
      addWorldMesh(interiorGroup, new THREE.BoxGeometry(0.62, 0.44, 0.54), celMat(0x547949), [2.15, 0.37, 0.45], 1.05); // olive battery crate

      // Blue Water Jugs + Yellow Work Lantern
      for (let j = 0; j < 3; j++) {
        const jug = addWorldMesh(interiorGroup, new THREE.CylinderGeometry(0.20, 0.21, 0.52, 10), celMat(0x2884d4), [0.35 + j * 0.44, 0.40, -0.68], 1.06);
        addWorldMesh(jug, new THREE.CylinderGeometry(0.06, 0.06, 0.08, 8), celMat(0xf8fafc), [0, 0.29, 0], 1.15);
      }
      const lantern = addWorldMesh(interiorGroup, new THREE.CylinderGeometry(0.11, 0.13, 0.26, 8), celMat(0xfbbf24), [0.42, 0.28, 0.35], 1.10);
      lantern.add(new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.12, 8), new THREE.MeshBasicMaterial({ color: 0xfff3c4 })));

      // Stylized Cel-Shaded Character (Head, Hair, Hoodie Torso, Limbs, Seated Bracing Pose)
      const figGroup = new THREE.Group();
      figGroup.position.set(1.08, 0.15, 0.08);
      figGroup.rotation.y = 0.35; // Angled slightly toward 3/4 camera
      interiorGroup.add(figGroup);
      // Lower seat box
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.56, 0.42, 0.50), celMat(0x4b5563), [0, 0.21, 0], 1.05);
      // Bent legs + work boots
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.18, 0.18, 0.44), celMat(0x2d3748), [-0.14, 0.44, 0.20], 1.07);
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.18, 0.18, 0.44), celMat(0x2d3748), [0.14, 0.44, 0.20], 1.07);
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.16, 0.40, 0.16), celMat(0x2d3748), [-0.14, 0.22, 0.36], 1.07);
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.16, 0.40, 0.16), celMat(0x2d3748), [0.14, 0.22, 0.36], 1.07);
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.18, 0.12, 0.24), celMat(0x5c3a21), [-0.14, 0.06, 0.40], 1.10);
      addWorldMesh(figGroup, new THREE.BoxGeometry(0.18, 0.12, 0.24), celMat(0x5c3a21), [0.14, 0.06, 0.40], 1.10);
      // Navy Hoodie Torso + Hoodie Collar
      const hoodieMat = celMat(0x2b5b96);
      const torso = addWorldMesh(figGroup, new THREE.BoxGeometry(0.46, 0.58, 0.28), hoodieMat, [0, 0.72, -0.02], 1.05);
      torso.rotation.x = 0.14;
      addWorldMesh(figGroup, new THREE.TorusGeometry(0.16, 0.06, 6, 12), hoodieMat, [0, 1.00, 0.01], 1.10).rotation.x = Math.PI / 2;
      // Articulated Arms bracing forward
      const skinMat = celMat(0xf0c19d);
      const armL = addWorldMesh(figGroup, new THREE.BoxGeometry(0.14, 0.42, 0.14), hoodieMat, [-0.28, 0.74, 0.12], 1.08);
      armL.rotation.x = -0.55; armL.rotation.z = -0.15;
      addWorldMesh(figGroup, new THREE.SphereGeometry(0.08, 8, 6), skinMat, [-0.26, 0.56, 0.28], 1.12);
      const armR = addWorldMesh(figGroup, new THREE.BoxGeometry(0.14, 0.42, 0.14), hoodieMat, [0.28, 0.74, 0.12], 1.08);
      armR.rotation.x = -0.55; armR.rotation.z = 0.15;
      addWorldMesh(figGroup, new THREE.SphereGeometry(0.08, 8, 6), skinMat, [0.26, 0.56, 0.28], 1.12);
      // Head + Hair Cap + Eyes
      addWorldMesh(figGroup, new THREE.SphereGeometry(0.22, 12, 10), skinMat, [0, 1.24, 0.06], 1.06);
      const hair = addWorldMesh(figGroup, new THREE.SphereGeometry(0.23, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.56), celMat(0x2c1d14), [0, 1.26, 0.04], 1.06);
      hair.rotation.x = -0.25;
      for (const ex of [-0.07, 0.07]) {
        const eye = new THREE.Mesh(new THREE.SphereGeometry(0.028, 6, 6), new THREE.MeshBasicMaterial({ color: 0x0b0a0c }));
        eye.position.set(ex, 1.25, 0.265);
        figGroup.add(eye);
      }

      // Waterproof Steel Hatch + Red Wheel on front-left bay
      const hatchGroup = new THREE.Group();
      hatchGroup.position.set(-2.02, 1.28, 1.32);
      c1Pivot.add(hatchGroup);
      addWorldMesh(hatchGroup, new THREE.BoxGeometry(1.32, 1.72, 0.16), celMat(0x525862), [0, 0, 0], 1.04);
      addWorldMesh(hatchGroup, new THREE.TorusGeometry(0.28, 0.06, 8, 18), celMat(0xd93838), [0.22, 0, 0.12], 1.12);

      // Snorkel Vent Pipe on roof right
      const snorkelGroup = new THREE.Group();
      snorkelGroup.position.set(2.05, 2.62, 0);
      c1Pivot.add(snorkelGroup);
      addWorldMesh(snorkelGroup, new THREE.CylinderGeometry(0.14, 0.16, 1.65, 12), celMat(0xa5aeb5), [0, 0.82, 0], 1.08);
      addWorldMesh(snorkelGroup, new THREE.BoxGeometry(0.55, 0.24, 0.38), celMat(0x474c54), [0.18, 1.68, 0], 1.08);

      // -----------------------------------------------------------
      // Anchor Piers & Steel Straps (Beat 3)
      // -----------------------------------------------------------
      const anchorGroup = new THREE.Group();
      scene.add(anchorGroup);
      const pierPositions = [[-2.9, 1.42], [2.9, 1.42], [-2.9, -1.42], [2.9, -1.42]];
      const piers = [];
      const straps = [];
      const pierMat = celMat(0x989da4);
      const strapMat = celMat(0xf59e0b);
      for (const [px, pz] of pierPositions) {
        const pier = addWorldMesh(anchorGroup, new THREE.CylinderGeometry(0.32, 0.38, 3.2, 10), pierMat, [px, -1.5, pz], 1.06, false, true);
        piers.push(pier);
        const strap = addWorldMesh(anchorGroup, new THREE.BoxGeometry(0.22, 1.45, 0.14), strapMat, [px, 0.58, pz > 0 ? pz - 0.04 : pz + 0.04], 1.09);
        straps.push(strap);
      }

      // Buried Floor Soil Mound
      const buryMound = addWorldMesh(scene, new THREE.BoxGeometry(7.2, 0.46, 2.4), celMat(0x5c3823), [0, -0.25, -0.10], 1.02, false, true);

      // Animated Storm-Surge Water (4 exterior perimeter slabs keeping waterproof interior DRY!)
      const waterMat = celMat(0xffffff, { map: waterTex, transparent: true, opacity: 0.86 });
      const floodWater = new THREE.Group();
      scene.add(floodWater);
      const wBoxes = [
        [52, 2.2, 22, 0, 0, 12.32],      // Front outside container (z = +1.32..+23.32)
        [52, 2.2, 26, 0, 0, -14.32],     // Back outside container (z = -27.32..-1.32)
        [23, 2.2, 2.64, -14.66, 0, 0],   // Left wing (x = -26.16..-3.16)
        [23, 2.2, 2.64, 14.66, 0, 0],    // Right wing (x = +3.16..+26.16)
      ];
      for (const [w, h, d, wx, wy, wz] of wBoxes) {
        const slab = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), waterMat);
        slab.position.set(wx, wy, wz);
        slab.receiveShadow = true;
        floodWater.add(slab);
      }

      // -----------------------------------------------------------
      // Callback Twist: Blue Container #2 + Bounce Physics + Seam Dust Burst
      // -----------------------------------------------------------
      const c2Group = new THREE.Group();
      scene.add(c2Group);
      const c2ColorMat = celMat(0xffffff, { map: blueSteelTex });
      const c2TrimMat = celMat(0x1b4778);
      addWorldMesh(c2Group, new THREE.BoxGeometry(6.28, 2.56, 2.58), c2ColorMat, [0, 1.28, 0], 1.02);
      for (let x = -2.75; x <= 2.75; x += 0.36) {
        addWorldMesh(c2Group, new THREE.BoxGeometry(0.12, 2.24, 2.64), c2TrimMat, [x, 1.28, 0], 1.04);
      }
      for (const sx of [-3.02, 3.02]) {
        for (const sy of [0.10, 2.48]) {
          for (const sz of [-1.22, 1.22]) {
            addWorldMesh(c2Group, new THREE.BoxGeometry(0.24, 0.24, 0.24), cornerMat, [sx, sy, sz], 1.08);
          }
        }
      }

      // Crane shadow disc on roof of c1
      const shadowDisc = new THREE.Mesh(
        new THREE.PlaneGeometry(6.4, 2.7),
        new THREE.MeshBasicMaterial({ color: 0x0b0a0c, transparent: true, opacity: 0.0 })
      );
      shadowDisc.rotation.x = -Math.PI / 2;
      shadowDisc.position.set(0, 2.66, 0);
      c1Pivot.add(shadowDisc);

      // Impact Seam Dust/Spray Burst Particles (28.00 -> 29.10s, soft cel mist puffs)
      const dustGroup = new THREE.Group();
      scene.add(dustGroup);
      const dustMat = new THREE.MeshBasicMaterial({ color: 0xeaf2f8, transparent: true, opacity: 0.82 });
      const dustPuffs = [];
      for (let i = 0; i < 24; i++) {
        const ang = (i / 24) * Math.PI * 2;
        const puff = new THREE.Mesh(new THREE.SphereGeometry(0.24 + (i % 3) * 0.06, 8, 6), dustMat);
        dustGroup.add(puff);
        dustPuffs.push({ mesh: puff, ang, speed: 1.5 + (i % 4) * 0.5, vy: 0.25 + (i % 3) * 0.18 });
      }

      // Deterministic Rain Streaks & Wind-Blown Debris Particles
      function seeded(i) {
        const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;
        return x - Math.floor(x);
      }
      const rainGroup = new THREE.Group();
      scene.add(rainGroup);
      const rainMat = new THREE.MeshBasicMaterial({ color: 0xdce8f0, transparent: true, opacity: 0.55 });
      const rainGeo = new THREE.BoxGeometry(0.025, 0.72, 0.025);
      const rainDrops = [];
      for (let i = 0; i < 105; i++) {
        const m = new THREE.Mesh(rainGeo, rainMat);
        m.rotation.z = -0.36;
        rainGroup.add(m);
        rainDrops.push({
          mesh: m,
          x0: (seeded(i * 3) - 0.5) * 24,
          y0: seeded(i * 3 + 1) * 14,
          z0: (seeded(i * 3 + 2) - 0.5) * 16 + 2.0,
          spd: 13 + seeded(i * 7) * 8,
        });
      }

      const debrisGroup = new THREE.Group();
      scene.add(debrisGroup);
      const debrisMat = celMat(0x526b36);
      const debrisItems = [];
      for (let i = 0; i < 18; i++) {
        const m = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.04, 0.11), debrisMat);
        debrisGroup.add(m);
        debrisItems.push({
          mesh: m,
          x0: (seeded(i * 13) - 0.5) * 20,
          y0: 0.4 + seeded(i * 17) * 4.5,
          z0: 1.8 + seeded(i * 19) * 3.5,
          spd: 9 + seeded(i * 23) * 6,
        });
      }

      const clamp01 = (v) => Math.max(0, Math.min(1, v));
      const lerp = (a, b, t) => a + (b - a) * t;
      const smoother = (t) => {
        t = clamp01(t);
        return t * t * t * (t * (t * 6 - 15) + 10);
      };
      function ramp(t, t0, t1) {
        return smoother((t - t0) / Math.max(0.001, t1 - t0));
      }

      function renderAt(t) {
        // 1. Storm Sky Clearing & Lightning Flash
        const clearAmt = ramp(t, 25.75, 26.55);
        const flash1 = Math.max(0, 1 - Math.abs(t - 6.82) / 0.08);
        const flash2 = Math.max(0, 1 - Math.abs(t - 18.12) / 0.08);
        const flash = Math.max(flash1, flash2) * (1 - clearAmt);

        const stormCol = new THREE.Color(0x6c8496);
        const sunnyCol = new THREE.Color(0x5b96db);
        const skyCol = stormCol.clone().lerp(sunnyCol, clearAmt).lerp(new THREE.Color(0xdbeafe), flash * 0.42);
        scene.background.copy(skyCol);
        scene.fog.color.copy(skyCol);
        sun.color.setHex(0xdfefff).lerp(new THREE.Color(0xfff1d6), clearAmt);
        hemi.intensity = lerp(0.92, 1.25, clearAmt) + flash * 0.35;
        lightningLight.intensity = flash * 3.2;
        boltMat.opacity = flash * 0.95;

        // Clouds drift & brighten
        cloudMat.color.setHex(0x4b5b67).lerp(new THREE.Color(0xdbeafe), clearAmt * 0.85);
        cloudMat.opacity = lerp(0.92, 0.35, clearAmt);
        for (const cl of clouds) {
          cl.group.position.x = ((cl.x0 + t * cl.spd + 32) % 64) - 32;
        }

        // Pine trees sway in storm wind
        const windPower = lerp(0.14, 0.02, clearAmt) * (0.4 + 0.6 * ramp(t, 5.10, 5.60));
        for (const p of pineGroups) {
          p.group.rotation.z = -windPower - Math.sin(t * 6.5 + p.phase) * (windPower * 0.65);
        }

        // Rain & Debris
        const rainAlpha = 0.58 * (1 - clearAmt);
        rainMat.opacity = rainAlpha;
        rainGroup.visible = rainAlpha > 0.02;
        for (const d of rainDrops) {
          const cy = ((d.y0 - t * d.spd) % 14 + 14) % 14 - 1;
          const cx = ((d.x0 + t * d.spd * 0.45) % 24 + 24) % 24 - 12;
          d.mesh.position.set(cx, cy, d.z0);
        }

        const debOn = ramp(t, 5.20, 5.60) * (1 - clearAmt);
        debrisGroup.visible = debOn > 0.02;
        for (const db of debrisItems) {
          const dx = ((db.x0 + t * db.spd) % 20 + 20) % 20 - 10;
          const dy = db.y0 + Math.sin(t * 7 + db.x0) * 0.45;
          db.mesh.position.set(dx, dy, db.z0);
          db.mesh.rotation.set(t * 4, t * 5.2, t * 3.1);
        }

        // 2. Container #1 Safe Golden Highlight (4.15 -> 5.15s)
        const safeGlow = ramp(t, 4.10, 4.30) * (1 - ramp(t, 4.95, 5.20));
        c1ColorMat.color.setHex(0xffffff).lerp(new THREE.Color(0xffe066), safeGlow * 0.55);

        // 3. Container #1 Flip (10.52 -> 11.98s) & Rewind (11.98 -> 12.35s)
        let flipAmt = 0;
        if (t >= 10.52 && t < 11.98) flipAmt = ramp(t, 10.52, 10.95);
        else if (t >= 11.98 && t < 12.35) flipAmt = 1.0 - ramp(t, 11.98, 12.35);
        c1Pivot.rotation.z = -flipAmt * 0.46;
        c1Pivot.position.x = flipAmt * 1.35;
        c1Pivot.position.y = 0.16 + Math.sin(flipAmt * Math.PI) * 0.52;
        c1Contact.material.opacity = 0.28 * (1 - flipAmt * 0.85);

        // 4. True Sliced Front-Wall Cutaway (No Ghost Alpha!)
        // Cutaway 1: brief empty check on "hollow steel box" (7.95 -> 9.25s)
        // Cutaway 2: rich interior reveal on "stock supplies inside" (21.85 -> 25.70s)
        const cut1 = ramp(t, 7.95, 8.20) * (1 - ramp(t, 9.05, 9.28));
        const cut2 = ramp(t, 21.85, 22.15) * (1 - ramp(t, 25.45, 25.75));
        const cutOpen = Math.max(cut1, cut2);

        // Clean solid door slide/retract when sliced open
        cutRimGroup.visible = cutOpen > 0.03;
        frontCutPanel.visible = cutOpen < 0.92;
        frontCutPanel.position.set(0.88, 1.29 - cutOpen * 1.65, 1.20 + cutOpen * 0.45);
        frontCutPanel.scale.set(1.0, Math.max(0.02, 1.0 - cutOpen), 1.0);

        interiorGroup.visible = cut2 > 0.04;
        intLight.intensity = cut2 * 5.8;
        c1InnerMat.emissiveIntensity = cut2 * 0.45;

        // 5. Earth Cutaway & Piers (12.00 -> 17.20s)
        const earthShow = ramp(t, 12.00, 12.36) * (1 - ramp(t, 17.00, 17.42));
        earthGroup.visible = earthShow > 0.02;
        earthGroup.position.y = lerp(-5.0, 0.0, earthShow);
        fgAsphalt.visible = earthShow < 0.08;

        const pierDrop = ramp(t, 12.40, 13.70);
        const strapDrop = ramp(t, 12.80, 14.30);
        anchorGroup.visible = t >= 12.36;
        for (let i = 0; i < piers.length; i++) {
          piers[i].position.y = lerp(2.2, -1.5, pierDrop);
          straps[i].position.y = lerp(3.4, 0.58, strapDrop);
          const pulse = ramp(t, 15.78, 16.00) * (1 - ramp(t, 16.80, 17.05));
          strapMat.color.setHex(0xf59e0b).lerp(new THREE.Color(0xfff08a), pulse);
        }

        const buryAmt = ramp(t, 14.65, 15.40);
        buryMound.visible = buryAmt > 0.01;
        buryMound.position.y = lerp(-0.55, 0.23, buryAmt);

        // 6. Storm Surge Water (animated UV foam offset, outside container!)
        const floodAmt = ramp(t, 17.30, 18.80) * (1 - ramp(t, 25.75, 26.55));
        floodWater.visible = floodAmt > 0.01;
        floodWater.position.y = lerp(-2.2, -0.52 + Math.sin(t * 4.2) * 0.04, floodAmt);
        waterTex.offset.set(t * 0.16, t * 0.08);

        // 7. Hatch (19.25s) & Snorkel (20.80s)
        const hatchAmt = ramp(t, 19.25, 19.95);
        hatchGroup.visible = hatchAmt > 0.01;
        hatchGroup.scale.setScalar(lerp(0.05, 1.0, hatchAmt));
        hatchGroup.children[1].rotation.z = hatchAmt * Math.PI * 2;

        const snkAmt = ramp(t, 20.80, 21.45);
        const snkCrush = ramp(t, 27.85, 28.02);
        snorkelGroup.visible = snkAmt > 0.01 && snkCrush < 0.94;
        snorkelGroup.scale.set(1.0, Math.max(0.05, snkAmt * (1.0 - snkCrush * 0.88)), 1.0);

        // 8. Final Blue Container #2 Slam + Bounce/Squash Physics + Seam Dust Burst
        c2Group.visible = t >= 27.28;
        let c2Y = 12.0;
        let squashY = 1.0, squashXZ = 1.0;
        if (t >= 27.30 && t < 28.00) {
          const d = (t - 27.30) / 0.70;
          c2Y = lerp(12.0, 2.66, d * d);
        } else if (t >= 28.00) {
          const dt = t - 28.00;
          const decay = Math.exp(-dt * 6.5);
          // Damped impact rebound + squash-stretch settle
          c2Y = 2.66 + Math.abs(Math.sin(dt * 14.0)) * 0.22 * decay;
          const sq = Math.sin(dt * 18.0) * 0.075 * decay;
          squashY = 1.0 - Math.max(-0.04, sq);
          squashXZ = 1.0 + (1.0 - squashY) * 0.45;
          // Slight sympathetic shock compression on bottom container
          c1Pivot.scale.y = 1.0 - Math.max(0, sq * 0.45);
        } else {
          c1Pivot.scale.y = 1.0;
        }
        c2Group.position.set(0, c2Y, 0);
        c2Group.scale.set(squashXZ, squashY, squashXZ);
        shadowDisc.material.opacity = ramp(t, 27.30, 27.95) * 0.46 * (1 - ramp(t, 27.98, 28.06));

        // Seam dust/spray burst (28.00 -> 29.10s)
        const dustT = (t - 28.00) / 1.10;
        dustGroup.visible = dustT >= 0.0 && dustT <= 1.0;
        if (dustGroup.visible) {
          dustMat.opacity = 0.88 * (1.0 - dustT * dustT);
          const sc = 0.5 + dustT * 1.1;
          for (const dp of dustPuffs) {
            const rad = 1.8 + dustT * dp.speed * 2.4;
            dp.mesh.position.set(Math.cos(dp.ang) * rad * 1.4, 2.82 + dp.vy * dustT - dustT * dustT * 0.6, Math.sin(dp.ang) * rad * 0.65);
            dp.mesh.scale.setScalar(sc * (1.0 - dustT * 0.4));
          }
        }

        // 9. Dynamic 35-42 deg 3/4 Perspective Camera Choreography (never flat side-on!)
        let camX = 9.0, camY = 4.2, camZ = 11.4, lookX = 0, lookY = 1.3, lookZ = 0;

        if (t < 5.20) {
          // Beat 1: Dynamic 39 deg 3/4 push-in showing red steel + side cargo wall
          const p = smoother(t / 5.20);
          camX = lerp(10.6, 8.2, p);
          camY = lerp(5.2, 3.8, p);
          camZ = lerp(12.8, 10.6, p);
          lookY = lerp(1.3, 1.25, p);
        } else if (t < 5.53) {
          // 10f whip-pan orbit to left-front 39 deg wind angle
          const p = smoother((t - 5.20) / 0.33);
          camX = lerp(8.2, -9.2, p);
          camY = lerp(3.8, 4.0, p);
          camZ = lerp(10.6, 11.4, p);
          lookY = 1.25;
        } else if (t < 11.98) {
          // Beat 2: Continuous 3/4 storm push & slight pull during container flip
          const p = (t - 5.53) / (11.98 - 5.53);
          const flipPull = ramp(t, 10.40, 10.95);
          camX = lerp(-9.2, -8.2, p) - flipPull * 0.6;
          camY = lerp(4.0, 4.5, p);
          camZ = lerp(11.4, 11.0, p) + flipPull * 1.2;
          lookX = flipAmt * 0.6;
          lookY = 1.3;
        } else if (t < 12.35) {
          // 11f whip-pan down to 36 deg underground cutaway angle
          const p = smoother((t - 11.98) / 0.37);
          camX = lerp(-8.8, 7.6, p);
          camY = lerp(4.5, 2.0, p);
          camZ = lerp(12.2, 12.4, p);
          lookY = lerp(1.3, -0.25, p);
        } else if (t < 17.00) {
          // Beat 3: Crane downward into concrete piers & rebar cutaway (both piers visible in 3/4)
          const p = (t - 12.35) / (17.00 - 12.35);
          camX = lerp(7.6, 6.8, p);
          camY = lerp(2.0, 1.5, p);
          camZ = lerp(12.4, 11.4, p);
          lookY = lerp(-0.25, -0.10, p);
        } else if (t < 18.85) {
          // Smooth crane up to 37 deg flood surge view
          const p = smoother((t - 17.00) / 1.85);
          camX = lerp(6.8, 8.4, p);
          camY = lerp(1.5, 4.2, p);
          camZ = lerp(11.4, 11.2, p);
          lookY = lerp(-0.10, 1.25, p);
        } else if (t < 21.85) {
          // Beat 4a: Orbit in 3/4 as hatch & snorkel weld on
          const p = (t - 18.85) / (21.85 - 18.85);
          camX = lerp(8.4, 6.8, p);
          camY = lerp(4.2, 3.3, p);
          camZ = lerp(11.2, 9.6, p);
          lookY = 1.3;
        } else if (t < 25.70) {
          // Beat 4b: Push in cleanly toward the warm #FFB347 sliced interior
          const p = smoother((t - 21.85) / (25.70 - 21.85));
          camX = lerp(6.8, 4.9, p);
          camY = lerp(3.3, 2.3, p);
          camZ = lerp(9.6, 7.8, p);
          lookX = lerp(0.0, 0.75, p);
          lookY = 1.25;
        } else {
          // Beat 5: Pull back high in elevated 3/4 for blue container drop
          const p = smoother((t - 25.70) / 2.20);
          camX = lerp(4.9, 10.2, p);
          camY = lerp(2.3, 6.2, p);
          camZ = lerp(7.8, 13.8, p);
          lookX = lerp(0.75, 0.0, p);
          lookY = lerp(1.25, 2.35, p);
        }

        // 8-frame impact camera shakes (flip 10.55..10.82s; final slam 28.00..28.27s)
        let shakeX = 0, shakeY = 0;
        if (t >= 10.55 && t <= 10.82) {
          const f = Math.round(t * 30);
          const env = 1.0 - (t - 10.55) / 0.27;
          shakeX = ((f % 2 === 0) ? 1 : -1) * 0.16 * env;
          shakeY = ((f % 3 === 0) ? 1 : -1) * 0.12 * env;
        } else if (t >= 28.00 && t <= 28.27) {
          const f = Math.round(t * 30);
          const env = 1.0 - (t - 28.00) / 0.27;
          shakeX = ((f % 2 === 0) ? 1 : -1) * 0.22 * env;
          shakeY = ((f % 2 === 0) ? -1 : 1) * 0.26 * env;
        }

        camera.position.set(camX + shakeX, camY + shakeY, camZ);
        camera.lookAt(lookX + shakeX * 0.45, lookY + shakeY * 0.45, lookZ);
        renderer.render(scene, camera);
      }

      window.addEventListener("hf-seek", (e) => renderAt(e.detail.time));
      renderAt(0);
    </script>
  </body>
</html>
"""


def main():
    wdata = json.loads(WORDS_JSON.read_text(encoding="utf-8"))
    groups = build_caption_groups(wdata["words"])
    (COMP_DIR / "captions.html").write_text(make_captions_html(groups), encoding="utf-8")
    (HF_DIR / "index.html").write_text(make_index_html(), encoding="utf-8")
    (ROOT / "caption_groups.json").write_text(json.dumps(groups, indent=2), encoding="utf-8")
    print(f"Built test_short_02 HF composition with {len(groups)} caption groups.")


if __name__ == "__main__":
    main()
