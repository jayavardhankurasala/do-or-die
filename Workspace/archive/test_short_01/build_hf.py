import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE_DIR = ROOT.parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.paths import SHARED_VENDOR_DIR  # noqa: E402

WORDS_JSON = ROOT / "voice" / "words.json"
HF_DIR = ROOT / "hf"
COMP_DIR = HF_DIR / "compositions"
COMP_DIR.mkdir(parents=True, exist_ok=True)
if (SHARED_VENDOR_DIR / "three" / "build").exists():
    vdst = HF_DIR / "assets" / "vendor"
    vdst.mkdir(parents=True, exist_ok=True)
    for fn in ("three.core.js", "three.module.js"):
        shutil.copy2(SHARED_VENDOR_DIR / "three" / "build" / fn, vdst / fn)


def build_caption_groups(words):
    groups = []
    cur = []
    for i, w in enumerate(words):
        txt = w["text"]
        cur.append(w)
        # Decide whether to break after this word
        next_gap = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 9.9
        char_len = sum(len(x["text"]) for x in cur) + len(cur) - 1
        is_long = len(txt) >= 9 or char_len >= 12
        should_break = (
            len(cur) >= 2
            or is_long
            or next_gap >= 0.14
            or i == len(words) - 1
        )
        if should_break:
            g_start = cur[0]["start"]
            # Hold slightly until next group starts (minus 1ms) or word end + 0.12s
            if i + 1 < len(words):
                g_end = min(words[i + 1]["start"] - 0.005, max(cur[-1]["end"] + 0.08, cur[-1]["end"]))
                # Actually fill tiny <80ms gaps cleanly so captions feel continuous like Style A
                if words[i + 1]["start"] - cur[-1]["end"] <= 0.12:
                    g_end = words[i + 1]["start"] - 0.002
                else:
                    g_end = cur[-1]["end"] + 0.10
            else:
                g_end = cur[-1]["end"] + 0.25
            text_str = " ".join(x["text"] for x in cur).lower()
            groups.append({
                "id": f"cap_{len(groups):03d}",
                "text": text_str,
                "start": round(g_start, 4),
                "end": round(max(g_start + 0.10, g_end), 4),
                "dur": round(max(0.10, g_end - g_start), 4),
            })
            cur = []
    return groups


def make_captions_html(groups):
    clips_html = []
    js_tweens = []
    for g in groups:
        cid = g["id"]
        s = g["start"]
        d = g["dur"]
        e = g["end"]
        # Adaptive font size for long words like 165-mile-per-hour
        fsize = 40 if len(g["text"]) >= 14 else (48 if len(g["text"]) >= 11 else 54)
        clips_html.append(
            f'    <div id="{cid}" class="clip cap-group" data-start="{s}" data-duration="{d}" data-layout-allow-safe-zone>\n'
            f'      <span id="{cid}_txt" class="cap-text" style="font-size:{fsize}px">{g["text"]}</span>\n'
            f'    </div>'
        )
        # 1-2 frame pop/bounce settle (~0.055s total), hard-kill at end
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
        background: #7b8682;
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
        background: rgba(18, 22, 28, 0.78);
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
        top: 300px;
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
        <!-- CAT 5 / 165 MPH Hero Callout (0.78 - 4.70s) -->
        <div id="badge-cat5" class="clip callout-wrap" style="top:204px;" data-start="0.78" data-duration="3.92" data-track-index="1">
          <div id="badge-cat5-inner">
            <div><span class="callout-big">CAT 5</span></div>
            <div><span class="callout-sub">165 MPH WINDS</span></div>
          </div>
        </div>

        <!-- PiP Uplift Diagram Card (9.90 - 12.25s) -->
        <div id="pip-uplift" class="clip" data-start="9.90" data-duration="2.35" data-track-index="1">
          <svg width="210" height="145" viewBox="0 0 210 145" xmlns="http://www.w3.org/2000/svg">
            <rect x="35" y="42" width="140" height="62" rx="4" fill="#b94938" stroke="#0b0a0c" stroke-width="5"/>
            <line x1="55" y1="45" x2="55" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="75" y1="45" x2="75" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="95" y1="45" x2="95" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="115" y1="45" x2="115" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="135" y1="45" x2="135" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <line x1="155" y1="45" x2="155" y2="101" stroke="#0b0a0c" stroke-width="3"/>
            <!-- Upward lift arrows -->
            <path d="M62 136 L62 114 L52 114 L67 96 L82 114 L72 114 L72 136 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M138 136 L138 114 L128 114 L143 96 L158 114 L148 114 L148 136 Z" fill="#ef4444" stroke="#0b0a0c" stroke-width="3"/>
            <path d="M22 30 L70 30" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
            <path d="M140 24 L192 24" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          </svg>
          <div class="pip-title">GIANT SAIL</div>
        </div>

        <!-- Red ! Alert on Flip (10.92 - 12.15s) -->
        <div id="alert-bang" class="clip" data-start="10.92" data-duration="1.23" data-track-index="2">
          <span id="alert-bang-inner" style="display:inline-block;">!</span>
        </div>

        <!-- << Rewind Badge (12.42 - 12.80s) -->
        <div id="badge-rew" class="clip speed-pill" data-start="12.42" data-duration="0.38" data-track-index="1" data-layout-allow-safe-zone>
          <span id="badge-rew-inner">&lt;&lt;</span>
        </div>

        <!-- >> Speed-Up Montage #1 (12.82 - 16.05s) -->
        <div id="badge-ff1" class="clip speed-pill" data-start="12.82" data-duration="3.23" data-track-index="1" data-layout-allow-safe-zone>
          <span id="badge-ff1-inner">&gt;&gt;</span>
        </div>

        <!-- WIND ANCHORING Callout (16.15 - 17.40s) -->
        <div id="badge-anchor" class="clip callout-wrap" style="top:204px;" data-start="16.15" data-duration="1.25" data-track-index="1">
          <div id="badge-anchor-inner">
            <div><span class="callout-big">WIND</span></div>
            <div><span class="callout-big">ANCHORING</span></div>
          </div>
        </div>

        <!-- >> Speed-Up Montage #2 (19.42 - 23.85s) -->
        <div id="badge-ff2" class="clip speed-pill" data-start="19.42" data-duration="4.43" data-track-index="1" data-layout-allow-safe-zone>
          <span id="badge-ff2-inner">&gt;&gt;</span>
        </div>

        <!-- WATERTIGHT HATCH Callout (19.65 - 21.10s) -->
        <div id="badge-hatch" class="clip callout-wrap" style="top:204px;" data-start="19.65" data-duration="1.45" data-track-index="2">
          <div id="badge-hatch-inner">
            <div><span class="callout-big callout-cyan" style="font-size:44px;">WATERTIGHT</span></div>
            <div><span class="callout-big callout-cyan" style="font-size:44px;">HATCH</span></div>
          </div>
        </div>

        <!-- SNORKEL VENT Callout (21.18 - 22.40s) -->
        <div id="badge-snorkel" class="clip callout-wrap" style="top:204px;" data-start="21.18" data-duration="1.22" data-track-index="2">
          <div id="badge-snorkel-inner">
            <div><span class="callout-big" style="font-size:46px;">SNORKEL VENT</span></div>
          </div>
        </div>

        <!-- STACKED IN! Callback Twist (27.95 - 30.00s) -->
        <div id="badge-twist" class="clip callout-wrap" style="top:204px;" data-start="27.95" data-duration="2.05" data-track-index="1">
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

      // Callout pop-in/out helpers (strictly fromTo, symmetric crisp settles)
      function popBadge(id, t0, dur) {
        const inner = id + "-inner";
        const t1 = t0 + dur;
        tl.fromTo(inner, { scale: 0.4, opacity: 0 }, { scale: 1.08, opacity: 1, duration: 0.10, ease: "power2.out" }, t0);
        tl.to(inner, { scale: 1.0, duration: 0.06, ease: "power2.inOut" }, t0 + 0.10);
        tl.to(inner, { scale: 0.65, opacity: 0, duration: 0.10, ease: "power2.in" }, t1 - 0.10);
      }

      popBadge("#badge-cat5", 0.78, 3.92);

      // PiP inset card: 4f (0.133s) scale-up, 3f (0.10s) scale-down
      tl.fromTo("#pip-uplift", { scale: 0.1, opacity: 0 }, { scale: 1.0, opacity: 1, duration: 0.133, ease: "power2.out" }, 9.90);
      tl.to("#pip-uplift", { scale: 0.1, opacity: 0, duration: 0.10, ease: "power2.in" }, 12.15);

      popBadge("#alert-bang", 10.92, 1.23);

      tl.fromTo("#badge-rew-inner", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 12.42);
      tl.fromTo("#badge-ff1-inner", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 12.82);
      tl.to("#badge-ff1-inner", { opacity: 0, duration: 0.06 }, 15.99);

      popBadge("#badge-anchor", 16.15, 1.25);

      tl.fromTo("#badge-ff2-inner", { opacity: 0 }, { opacity: 1, duration: 0.05 }, 19.42);
      tl.to("#badge-ff2-inner", { opacity: 0, duration: 0.06 }, 23.79);

      popBadge("#badge-hatch", 19.65, 1.45);
      popBadge("#badge-snorkel", 21.18, 1.22);
      popBadge("#badge-twist", 27.95, 2.05);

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
      renderer.toneMappingExposure = 1.08;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0x88948e);
      scene.fog = new THREE.Fog(0x98a49e, 24, 95);

      const camera = new THREE.PerspectiveCamera(40, 720 / 1280, 0.2, 150);

      // 3-step cel gradient map (nearest filter = crisp cel bands)
      const gradData = new Uint8Array([92, 92, 92, 255, 188, 188, 188, 255, 255, 255, 255, 255]);
      const toonGrad = new THREE.DataTexture(gradData, 3, 1, THREE.RGBAFormat);
      toonGrad.minFilter = THREE.NearestFilter;
      toonGrad.magFilter = THREE.NearestFilter;
      toonGrad.needsUpdate = true;

      function celMat(hex, opts = {}) {
        return new THREE.MeshToonMaterial({
          color: hex,
          gradientMap: toonGrad,
          ...opts,
        });
      }

      const inkMats = [];
      function addOutline(mesh, scale = 1.035, thicknessOffset = 0.0) {
        const mat = new THREE.MeshBasicMaterial({
          color: 0x0b0a0c,
          side: THREE.BackSide,
          transparent: true,
          opacity: 1.0,
        });
        inkMats.push(mat);
        const outline = new THREE.Mesh(mesh.geometry, mat);
        outline.scale.setScalar(scale);
        if (thicknessOffset) outline.position.y += thicknessOffset;
        mesh.add(outline);
        return { outline, mat };
      }

      // Lighting
      const hemi = new THREE.HemisphereLight(0xc2d0cc, 0x5c6b42, 1.15);
      scene.add(hemi);
      const sun = new THREE.DirectionalLight(0xfff1d6, 1.35);
      sun.position.set(10, 18, 14);
      scene.add(sun);

      // Sky dome backdrop gradient
      const skyGeo = new THREE.SphereGeometry(85, 24, 16);
      const skyMat = new THREE.MeshBasicMaterial({ color: 0x899690, side: THREE.BackSide });
      const skyDome = new THREE.Mesh(skyGeo, skyMat);
      scene.add(skyDome);

      // Ground lawn + soil cutaway slab
      const groundGroup = new THREE.Group();
      scene.add(groundGroup);

      const grassMat = celMat(0x7d9549);
      const grass = new THREE.Mesh(new THREE.BoxGeometry(60, 0.5, 60), grassMat);
      grass.position.set(0, -0.25, -4);
      groundGroup.add(grass);

      // Concrete pad under container
      const padMat = celMat(0x8c9296);
      const pad = new THREE.Mesh(new THREE.BoxGeometry(8.6, 0.16, 4.4), padMat);
      pad.position.set(0, 0.06, 0);
      addOutline(pad, 1.02);
      groundGroup.add(pad);

      // Underground earth cross-section cutaway (front plane z = +1.15, behind front anchor piers)
      const earthGroup = new THREE.Group();
      scene.add(earthGroup);
      const soilMat = celMat(0x633c26);
      const soilBlock = new THREE.Mesh(new THREE.BoxGeometry(22, 4.5, 6.2), soilMat);
      soilBlock.position.set(0, -2.55, -1.95);
      earthGroup.add(soilBlock);

      const subSoilMat = celMat(0x4b2c1b);
      const subSoil = new THREE.Mesh(new THREE.BoxGeometry(22, 2.2, 6.24), subSoilMat);
      subSoil.position.set(0, -3.7, -1.95);
      earthGroup.add(subSoil);

      // Soil pebbles & roots on front cutaway face
      const pebbleMat = celMat(0x8f7a68);
      for (let i = 0; i < 22; i++) {
        const s = ((i * 73) % 19) / 19;
        const px = -8.5 + ((i * 1.37) % 17.0);
        const py = -0.8 - ((i * 0.67) % 3.2);
        const p = new THREE.Mesh(new THREE.DodecahedronGeometry(0.11 + s * 0.11, 0), pebbleMat);
        p.position.set(px, py, 1.18);
        addOutline(p, 1.18);
        earthGroup.add(p);
      }

      // Distant trees & coastal fence posts (style A background depth)
      const treeTrunkMat = celMat(0x6b4730);
      const treeCrownMat = celMat(0x557d3e);
      for (let i = -5; i <= 5; i++) {
        if (Math.abs(i) <= 2) continue;
        const tx = i * 5.2 + ((i * 13) % 3) * 0.4;
        const tz = -16 - (Math.abs(i) % 3) * 2.5;
        const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.24, 2.0, 8), treeTrunkMat);
        trunk.position.set(tx, 1.0, tz);
        addOutline(trunk, 1.08);
        scene.add(trunk);
        const crown = new THREE.Mesh(new THREE.DodecahedronGeometry(1.15, 1), treeCrownMat);
        crown.position.set(tx, 2.5, tz);
        addOutline(crown, 1.05);
        scene.add(crown);
      }

      // Container #1 Group (pivot at base center)
      const c1Pivot = new THREE.Group();
      c1Pivot.position.set(0, 0.14, 0);
      scene.add(c1Pivot);

      const c1ShellGroup = new THREE.Group();
      c1Pivot.add(c1ShellGroup);

      const c1Color = 0xb94938;
      const c1MainMat = celMat(c1Color, { transparent: true, opacity: 1.0 });
      const c1TrimMat = celMat(0x8f3224, { transparent: true, opacity: 1.0 });
      const c1ShellOutlines = [];

      function addShellMesh(geo, mat, pos, outScale = 1.03) {
        const m = new THREE.Mesh(geo, mat);
        m.position.set(...pos);
        const o = addOutline(m, outScale);
        c1ShellOutlines.push(o.mat);
        c1ShellGroup.add(m);
        return m;
      }

      // Main container box (6.2 x 2.6 x 2.5)
      const c1Body = addShellMesh(new THREE.BoxGeometry(6.2, 2.6, 2.5), c1MainMat, [0, 1.3, 0], 1.022);
      // Corrugated vertical ribs on front & back
      for (let x = -2.75; x <= 2.75; x += 0.36) {
        addShellMesh(new THREE.BoxGeometry(0.14, 2.28, 2.58), c1TrimMat, [x, 1.3, 0], 1.05);
      }
      // Top & bottom corner rails
      addShellMesh(new THREE.BoxGeometry(6.32, 0.16, 2.62), c1TrimMat, [0, 2.56, 0], 1.03);
      addShellMesh(new THREE.BoxGeometry(6.32, 0.16, 2.62), c1TrimMat, [0, 0.08, 0], 1.03);

      // Waterproof Steel Hatch + Red Wheel on front-left
      const hatchGroup = new THREE.Group();
      hatchGroup.position.set(-1.35, 1.25, 1.30);
      c1Pivot.add(hatchGroup);
      const hatchMat = celMat(0x525862);
      const hatchPlate = new THREE.Mesh(new THREE.BoxGeometry(1.35, 1.75, 0.16), hatchMat);
      addOutline(hatchPlate, 1.05);
      hatchGroup.add(hatchPlate);
      const wheelMat = celMat(0xd93838);
      const hatchWheel = new THREE.Mesh(new THREE.TorusGeometry(0.28, 0.06, 8, 18), wheelMat);
      hatchWheel.position.set(0.25, 0, 0.12);
      addOutline(hatchWheel, 1.12);
      hatchGroup.add(hatchWheel);

      // Snorkel Vent Pipe on roof right
      const snorkelGroup = new THREE.Group();
      snorkelGroup.position.set(1.85, 2.62, 0);
      c1Pivot.add(snorkelGroup);
      const pipeMat = celMat(0xa5aeb5);
      const sVert = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 1.65, 12), pipeMat);
      sVert.position.set(0, 0.82, 0);
      addOutline(sVert, 1.09);
      snorkelGroup.add(sVert);
      const sCap = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.24, 0.38), celMat(0x474c54));
      sCap.position.set(0.18, 1.68, 0);
      addOutline(sCap, 1.09);
      snorkelGroup.add(sCap);

      // Interior Supplies (revealed during X-ray mode!)
      const interiorGroup = new THREE.Group();
      c1Pivot.add(interiorGroup);
      // Warm interior work light
      const intLight = new THREE.PointLight(0xffcf70, 0.0, 9);
      intLight.position.set(0, 2.1, 0);
      interiorGroup.add(intLight);
      const lampBulb = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), new THREE.MeshBasicMaterial({ color: 0xffe07d }));
      lampBulb.position.set(0, 2.22, 0);
      interiorGroup.add(lampBulb);
      // Water jugs (blue)
      for (let j = 0; j < 3; j++) {
        const jug = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.62, 10), celMat(0x2d8ad6));
        jug.position.set(-2.1 + j * 0.56, 0.45, -0.35);
        addOutline(jug, 1.09);
        interiorGroup.add(jug);
      }
      // Orange supply crates
      for (let c = 0; c < 2; c++) {
        const crate = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.55, 0.72), celMat(0xe87d2c));
        crate.position.set(1.55 + c * 0.82, 0.42, -0.25);
        addOutline(crate, 1.07);
        interiorGroup.add(crate);
      }
      // Green battery bank
      const batt = new THREE.Mesh(new THREE.BoxGeometry(0.68, 0.75, 0.52), celMat(0x43aa5c));
      batt.position.set(1.9, 1.08, -0.30);
      addOutline(batt, 1.07);
      interiorGroup.add(batt);
      // Seated survivor stylized figure
      const figGroup = new THREE.Group();
      figGroup.position.set(0.2, 0.15, 0.1);
      const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.24, 0.5, 4, 8), celMat(0x386bb5));
      torso.position.set(0, 0.55, 0);
      addOutline(torso, 1.09);
      figGroup.add(torso);
      const head = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), celMat(0xf0c29e));
      head.position.set(0, 1.12, 0);
      addOutline(head, 1.09);
      figGroup.add(head);
      interiorGroup.add(figGroup);

      // Anchor Piers & Steel Straps (Beat 3)
      const anchorGroup = new THREE.Group();
      scene.add(anchorGroup);
      const pierPositions = [[-2.9, 1.42], [2.9, 1.42], [-2.9, -1.42], [2.9, -1.42]];
      const piers = [];
      const straps = [];
      const pierMat = celMat(0x989da4);
      const strapMat = celMat(0xf59e0b);
      for (const [px, pz] of pierPositions) {
        const pier = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.38, 3.2, 10), pierMat);
        pier.position.set(px, -1.5, pz);
        addOutline(pier, 1.07);
        anchorGroup.add(pier);
        piers.push(pier);

        const strap = new THREE.Mesh(new THREE.BoxGeometry(0.22, 1.45, 0.14), strapMat);
        strap.position.set(px, 0.58, pz > 0 ? pz - 0.04 : pz + 0.04);
        addOutline(strap, 1.10);
        anchorGroup.add(strap);
        straps.push(strap);
      }

      // Buried Floor Soil Mounds (Beat 3)
      const buryMound = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.48, 2.4), celMat(0x5c3823));
      buryMound.position.set(0, -0.25, -0.10);
      addOutline(buryMound, 1.02);
      scene.add(buryMound);

      // Floodwater Surge Slab (Beat 4)
      const waterMat = celMat(0x2c6f7e, { transparent: true, opacity: 0.78 });
      const floodWater = new THREE.Mesh(new THREE.BoxGeometry(44, 2.2, 34), waterMat);
      floodWater.position.set(0, -1.4, -2);
      scene.add(floodWater);

      // Callback Twist: Giant Blue Container #2
      const c2Group = new THREE.Group();
      scene.add(c2Group);
      const c2Mat = celMat(0x2b6cb0);
      const c2Body = new THREE.Mesh(new THREE.BoxGeometry(6.3, 2.6, 2.55), c2Mat);
      c2Body.position.set(0, 1.3, 0);
      addOutline(c2Body, 1.022);
      c2Group.add(c2Body);
      for (let x = -2.75; x <= 2.75; x += 0.36) {
        const rib = new THREE.Mesh(new THREE.BoxGeometry(0.14, 2.28, 2.63), celMat(0x1f4f85));
        rib.position.set(x, 1.3, 0);
        addOutline(rib, 1.05);
        c2Group.add(rib);
      }
      // Crane shadow disc on roof
      const shadowDisc = new THREE.Mesh(
        new THREE.PlaneGeometry(6.5, 2.8),
        new THREE.MeshBasicMaterial({ color: 0x0b0a0c, transparent: true, opacity: 0.0 })
      );
      shadowDisc.rotation.x = -Math.PI / 2;
      shadowDisc.position.set(0, 2.76, 0);
      c1Pivot.add(shadowDisc);

      // Seeded deterministic storm rain & wind streaks
      function seeded(i) {
        const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;
        return x - Math.floor(x);
      }
      const rainGroup = new THREE.Group();
      scene.add(rainGroup);
      const rainMat = new THREE.MeshBasicMaterial({ color: 0xdce6e8, transparent: true, opacity: 0.55 });
      const rainGeo = new THREE.BoxGeometry(0.03, 0.65, 0.03);
      const rainDrops = [];
      for (let i = 0; i < 95; i++) {
        const m = new THREE.Mesh(rainGeo, rainMat);
        m.rotation.z = -0.35;
        rainGroup.add(m);
        rainDrops.push({
          mesh: m,
          x0: (seeded(i * 3) - 0.5) * 18,
          y0: seeded(i * 3 + 1) * 12,
          z0: (seeded(i * 3 + 2) - 0.5) * 10 + 1.5,
          spd: 12 + seeded(i * 7) * 8,
        });
      }

      // Wind arrow streaks (white horizontal chevrons)
      const windGroup = new THREE.Group();
      scene.add(windGroup);
      const windMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.85 });
      const windArrows = [];
      for (let i = 0; i < 14; i++) {
        const w = new THREE.Mesh(new THREE.BoxGeometry(1.4, 0.07, 0.07), windMat);
        windGroup.add(w);
        windArrows.push({
          mesh: w,
          x0: (seeded(i * 11) - 0.5) * 14,
          y0: 0.35 + seeded(i * 13) * 2.8,
          z0: 1.55 + seeded(i * 17) * 1.4,
          spd: 11 + seeded(i * 19) * 6,
        });
      }

      // Math helpers
      const clamp01 = (v) => Math.max(0, Math.min(1, v));
      const lerp = (a, b, t) => a + (b - a) * t;
      const smooth = (t) => {
        t = clamp01(t);
        return t * t * (3 - 2 * t);
      };
      const smoother = (t) => {
        t = clamp01(t);
        return t * t * t * (t * (t * 6 - 15) + 10);
      };
      function ramp(t, t0, t1) {
        return smoother((t - t0) / Math.max(0.001, t1 - t0));
      }

      function renderAt(t) {
        // 1. Sky & Storm Clearing (26.10 -> 26.75s)
        const clearAmt = ramp(t, 26.10, 26.75);
        const stormCol = new THREE.Color(0x88948e);
        const sunnyCol = new THREE.Color(0x5b96db);
        const skyCol = stormCol.clone().lerp(sunnyCol, clearAmt);
        scene.background.copy(skyCol);
        skyMat.color.copy(skyCol);
        scene.fog.color.copy(skyCol);
        hemi.intensity = lerp(1.15, 1.35, clearAmt);

        // Rain intensity drops cleanly as storm passes
        const rainAlpha = 0.58 * (1 - clearAmt);
        rainMat.opacity = rainAlpha;
        rainGroup.visible = rainAlpha > 0.02;
        for (const d of rainDrops) {
          const cy = ((d.y0 - t * d.spd) % 12 + 12) % 12 - 1;
          const cx = ((d.x0 + t * d.spd * 0.45) % 18 + 18) % 18 - 9;
          d.mesh.position.set(cx, cy, d.z0);
        }

        // Wind streaks active 5.20 -> 26.10s
        const windOn = ramp(t, 5.20, 5.55) * (1 - ramp(t, 25.90, 26.35));
        windMat.opacity = 0.85 * windOn;
        windGroup.visible = windOn > 0.02;
        for (const a of windArrows) {
          const wx = ((a.x0 + t * a.spd) % 16 + 16) % 16 - 8;
          a.mesh.position.set(wx, a.y0, a.z0);
        }

        // 2. Container #1 amber highlight ("you think you're safe" 4.15 -> 5.15s)
        const safeGlow = ramp(t, 4.10, 4.30) * (1 - ramp(t, 4.95, 5.20));
        c1MainMat.color.setHex(c1Color).lerp(new THREE.Color(0xe5a93b), safeGlow * 0.65);

        // 3. Container #1 tilt/flip (10.92 -> 12.42s) & << rewind (12.42 -> 12.75s)
        let flipAmt = 0;
        if (t >= 10.92 && t < 12.42) {
          flipAmt = ramp(t, 10.92, 11.35);
        } else if (t >= 12.42 && t < 12.75) {
          flipAmt = 1.0 - ramp(t, 12.42, 12.75);
        }
        c1Pivot.rotation.z = -flipAmt * 0.48;
        c1Pivot.position.x = flipAmt * 1.45;
        c1Pivot.position.y = 0.14 + Math.sin(flipAmt * Math.PI) * 0.55;

        // 4. Earth Cutaway & Piers + Straps (12.42 -> 17.60s)
        const earthShow = ramp(t, 12.42, 12.80) * (1 - ramp(t, 17.40, 17.85));
        earthGroup.visible = earthShow > 0.02;
        earthGroup.position.y = lerp(-5.0, 0.0, earthShow);
        grass.visible = earthShow < 0.5;

        const pierDrop = ramp(t, 12.85, 14.20);
        const strapDrop = ramp(t, 13.10, 14.65);
        const anchorVis = t >= 12.80;
        anchorGroup.visible = anchorVis;
        for (let i = 0; i < piers.length; i++) {
          piers[i].position.y = lerp(2.2, -1.5, pierDrop);
          straps[i].position.y = lerp(3.4, 0.58, strapDrop);
          // Pulse gold on "WIND ANCHORING" (16.15 -> 17.30s)
          const pulse = ramp(t, 16.15, 16.35) * (1 - ramp(t, 17.15, 17.40));
          strapMat.color.setHex(0xf59e0b).lerp(new THREE.Color(0xffe066), pulse);
        }

        // Bury floor mound (15.05 -> 15.80s)
        const buryAmt = ramp(t, 15.05, 15.80);
        buryMound.visible = buryAmt > 0.01;
        buryMound.position.y = lerp(-0.55, 0.24, buryAmt);

        // 5. Floodwater Surge (17.80 -> 26.70s)
        const floodAmt = ramp(t, 17.80, 19.15) * (1 - ramp(t, 26.05, 26.75));
        floodWater.visible = floodAmt > 0.01;
        floodWater.position.y = lerp(-2.2, -0.32 + Math.sin(t * 4.5) * 0.05, floodAmt);

        // 6. Waterproof Hatch (19.65 -> 20.65s) & Snorkel Vent (21.18 -> 21.95s)
        const hatchAmt = ramp(t, 19.65, 20.30);
        hatchGroup.visible = hatchAmt > 0.01;
        hatchGroup.scale.setScalar(lerp(0.05, 1.0, hatchAmt));
        hatchWheel.rotation.z = hatchAmt * Math.PI * 2;

        const snkAmt = ramp(t, 21.18, 21.85);
        // Crush/compress snorkel when container #2 slams down at 28.35s
        const snkCrush = ramp(t, 28.18, 28.38);
        snorkelGroup.visible = snkAmt > 0.01 && snkCrush < 0.95;
        snorkelGroup.scale.set(1.0, Math.max(0.05, snkAmt * (1.0 - snkCrush * 0.85)), 1.0);

        // 7. Translucent X-Ray Shell (Beat 2: 8.25->9.45s brief hollow check; Beat 4: 22.42->24.15s full interior supplies)
        const xray1 = ramp(t, 8.25, 8.42) * (1 - ramp(t, 9.30, 9.55));
        const xray2 = ramp(t, 22.42, 22.56) * (1 - ramp(t, 23.98, 24.16));
        const xray = Math.max(xray1, xray2);
        const hullOpacity = lerp(1.0, 0.24, xray);
        c1MainMat.opacity = hullOpacity;
        c1TrimMat.opacity = hullOpacity;
        for (const m of c1ShellOutlines) {
          m.opacity = lerp(1.0, 0.25, xray);
        }
        // Show full supplies during Beat 4 X-ray (empty hollow during Beat 2!)
        interiorGroup.visible = xray2 > 0.05;
        intLight.intensity = xray2 * 2.4;

        // 8. Callback Twist: Container #2 Drop (27.60 -> 30.00s)
        const dropAmt = ramp(t, 27.65, 28.35);
        c2Group.visible = t >= 27.60;
        c2Group.position.set(0, lerp(11.5, 2.75, dropAmt * dropAmt), 0);
        shadowDisc.material.opacity = ramp(t, 27.55, 28.25) * 0.45 * (1 - ramp(t, 28.32, 28.40));

        // 9. Camera Choreography (continuous symmetric ease-in-out + 7-15f whip-pans + creeping push-ins)
        // Base path across beats
        let camX = 0, camY = 2.6, camZ = 14.5, lookX = 0, lookY = 1.2, lookZ = 0;

        if (t < 5.25) {
          // Beat 1: smooth push-in from wide to 3/4 hero
          const p = smoother(t / 5.25);
          camX = lerp(5.8, 3.6, p);
          camY = lerp(3.4, 2.5, p);
          camZ = lerp(16.8, 14.5, p);
          lookY = lerp(1.3, 1.25, p);
        } else if (t < 5.58) {
          // 10f (0.33s) crisp whip-pan orbit to front-left wind angle
          const p = smoother((t - 5.25) / 0.33);
          camX = lerp(3.6, -4.0, p);
          camY = lerp(2.5, 2.3, p);
          camZ = lerp(14.5, 16.4, p);
          lookY = 1.25;
        } else if (t < 12.42) {
          // Beat 2: slow creeping push-in during wind uplift & flip
          const p = (t - 5.58) / (12.42 - 5.58);
          camX = lerp(-4.0, -2.6, p);
          camY = lerp(2.3, 2.6, p);
          camZ = lerp(16.4, 15.2, p);
          lookX = flipAmt * 0.7;
          lookY = 1.3;
        } else if (t < 12.75) {
          // 10f (0.33s) crisp whip-pan to cutaway front-3/4 view
          const p = smoother((t - 12.42) / 0.33);
          camX = lerp(-2.6, 0.8, p);
          camY = lerp(2.6, 1.7, p);
          camZ = lerp(15.2, 16.6, p);
          lookY = lerp(1.3, 0.4, p);
        } else if (t < 17.42) {
          // Beat 3: slow creeping zoom-in on earth cutaway & anchor piers
          const p = (t - 12.75) / (17.42 - 12.75);
          camX = lerp(0.8, 1.4, p);
          camY = lerp(1.7, 1.4, p);
          camZ = lerp(16.6, 15.6, p);
          lookY = 0.45;
        } else if (t < 18.20) {
          // Smooth crane up/back for storm surge flood
          const p = smoother((t - 17.42) / 0.78);
          camX = lerp(2.4, 3.8, p);
          camY = lerp(1.4, 3.0, p);
          camZ = lerp(14.2, 15.6, p);
          lookY = lerp(0.45, 1.4, p);
        } else if (t < 24.00) {
          // Beat 4: continuous creeping push-in on hatch, snorkel & X-ray interior
          const p = (t - 18.20) / (24.00 - 18.20);
          camX = lerp(3.8, 1.8, p);
          camY = lerp(3.0, 2.5, p);
          camZ = lerp(15.6, 13.6, p);
          lookY = 1.45;
        } else if (t < 26.10) {
          // Beat 5a: steady tight storm resilience orbit
          const p = (t - 24.00) / (26.10 - 24.00);
          camX = lerp(1.8, 3.2, p);
          camY = lerp(2.5, 2.9, p);
          camZ = lerp(13.6, 14.4, p);
          lookY = 1.5;
        } else {
          // Beat 5b: smooth pull-back reveal for second container drop
          const p = smoother((t - 26.10) / 2.40);
          camX = lerp(3.2, 5.2, p);
          camY = lerp(2.9, 4.4, p);
          camZ = lerp(14.4, 17.2, p);
          lookY = lerp(1.5, 2.3, p);
        }

        // Sign-flipping impact shakes (9f on flip 10.95..11.25s; 8f on container drop 28.35..28.62s)
        let shakeX = 0, shakeY = 0;
        if (t >= 10.95 && t <= 11.25) {
          const f = Math.round(t * 30);
          const env = 1.0 - (t - 10.95) / 0.30;
          shakeX = ((f % 2 === 0) ? 1 : -1) * 0.16 * env;
          shakeY = ((f % 3 === 0) ? 1 : -1) * 0.12 * env;
        } else if (t >= 28.35 && t <= 28.62) {
          const f = Math.round(t * 30);
          const env = 1.0 - (t - 28.35) / 0.27;
          shakeX = ((f % 2 === 0) ? 1 : -1) * 0.20 * env;
          shakeY = ((f % 2 === 0) ? -1 : 1) * 0.24 * env;
        }

        camera.position.set(camX + shakeX, camY + shakeY, camZ);
        camera.lookAt(lookX + shakeX * 0.5, lookY + shakeY * 0.5, lookZ);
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
    # Save storyboard/caption groups for audio cue alignment
    (ROOT / "caption_groups.json").write_text(json.dumps(groups, indent=2), encoding="utf-8")
    print(f"Built HF composition with {len(groups)} caption groups.")


if __name__ == "__main__":
    main()
