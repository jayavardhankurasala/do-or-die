#!/usr/bin/env python3
"""Build 3D Three.js + HyperFrames composition for venus_bedroom (Style A, 35-40s loopable)."""

from __future__ import annotations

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
from lib.paths import FONTS_DIR, SHARED_VENDOR_DIR  # noqa: E402
from lib.ref_style import js_ref_cel_helpers, validate_composition_against_ref_style  # noqa: E402
from lib.scene_js import js_seeded_fn, resolve_dimensions  # noqa: E402

ROOT = WORKSPACE_DIR / "venus_bedroom"
HF_DIR = ROOT / "hf"
COMP_DIR = HF_DIR / "compositions"
VOICE_DIR = ROOT / "voice"

CHANNEL_HANDLES = {
    "en": "@cosmos-en",
    "hi": "@gamma-hin",
    "te": "@cosmos-tel",
}


def load_timing_en() -> tuple[dict, list[dict]]:
    words_data = json.loads((VOICE_DIR / "words_en.json").read_text(encoding="utf-8"))
    summary = json.loads((VOICE_DIR / "timing_summary.json").read_text(encoding="utf-8"))["en"]
    shots = {int(s["shot"]): s for s in summary["shots"]}
    cues = {
        "duration": float(summary["recommended_total_duration_s"]),
        "s1": float(shots[1]["start_s"]),
        "s2": float(shots[2]["start_s"]),
        "s3": float(shots[3]["start_s"]),
        "s4": float(shots[4]["start_s"]),
        "s4_timer": float(shots[4]["timer_s"]),
        "s5": float(shots[5]["start_s"]),
        "s6": float(shots[6]["start_s"]),
        "s6_balloon": float(shots[6]["balloon_call_s"]),
        "s7": float(shots[7]["start_s"]),
        "s7_speech": float(shots[7]["speech_start_s"]),
        "s7_acid": float(shots[7]["acid_reveal_s"]),
        "stop_down_start": float(summary["stop_down_start_s"]),
        "stop_down_dur": float(summary["stop_down_duration_s"]),
    }
    return cues, words_data["words"]


def sync_assets() -> None:
    dst_vendor = HF_DIR / "assets" / "vendor"
    if SHARED_VENDOR_DIR.exists():
        dst_vendor.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SHARED_VENDOR_DIR, dst_vendor, dirs_exist_ok=True)
    dst_fonts = HF_DIR / "assets" / "fonts"
    dst_fonts.mkdir(parents=True, exist_ok=True)
    for fname in ("Montserrat-ExtraBold.ttf",):
        src = FONTS_DIR / fname
        if src.exists():
            shutil.copy2(src, dst_fonts / fname)
    hf_cfg = HF_DIR / "hyperframes.json"
    if not hf_cfg.exists():
        hf_cfg.write_text(
            json.dumps(
                {
                    "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                    "paths": {
                        "blocks": "compositions",
                        "components": "compositions/components",
                        "assets": "assets",
                    },
                    "media": {"autoProxy": True},
                },
                indent=2,
            ),
            encoding="utf-8",
        )


def make_captions_html(groups: list[dict], aspect: str = "9:16") -> str:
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
        fsize = 45 if len(g["text"]) <= 13 else 39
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

    return f"""<template>
  <style>
    @font-face {{
      font-family: "MontserratCap";
      src: url("assets/fonts/Montserrat-ExtraBold.ttf") format("truetype");
      font-weight: 800;
      font-style: normal;
    }}
    #root {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      overflow: visible;
      font-family: "MontserratCap", sans-serif;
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
      font-family: "MontserratCap", sans-serif;
      font-weight: 800;
      line-height: 1.08;
      color: #ffffff;
      letter-spacing: -0.02em;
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
{chr(10).join(clips_html)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js_tweens)}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""


def make_index_html(cues: dict, resolution: str = "720p", aspect: str = "9:16") -> str:
    dur = cues["duration"]
    w_px, h_px = resolve_dimensions(resolution=resolution, aspect=aspect)
    is_landscape = aspect == "16:9"
    base_hud_w = 1280 if is_landscape else 720
    base_hud_h = 720 if is_landscape else 1280
    hud_scale = w_px / base_hud_w
    cam_fov = 34 if is_landscape else 42

    hud_scale_css = (
        f"\n        width: {base_hud_w}px;\n        height: {base_hud_h}px;\n        transform: scale({hud_scale:g});\n        transform-origin: top left;"
        if abs(hud_scale - 1.0) > 1e-6
        else ""
    )
    landscape_css = (
        "\n      .top-callout { top: 44px; }"
        "\n      #badge-ff { top: 20px; }"
        "\n      #venera-timer { top: 108px; }"
        if is_landscape
        else ""
    )

    s2 = cues["s2"]
    s3 = cues["s3"]
    s4 = cues["s4"]
    s4t = cues["s4_timer"]
    s5 = cues["s5"]
    s6 = cues["s6"]
    s6b = cues["s6_balloon"]
    s7a = cues["s7_acid"]

    d_s2 = round(max(1.2, s3 - s2 - 0.15), 3)
    d_s3 = round(max(1.2, s4 - s3 - 0.15), 3)
    d_ff = round(max(0.9, s4t - s4 - 0.05), 3)
    d_tm = round(max(1.4, s5 - s4t - 0.10), 3)
    d_s6 = round(max(2.0, s6b - s6 - 0.20), 3)
    d_city = round(max(1.5, cues["s7"] - s6b - 0.20), 3)
    d_acid = round(max(1.2, dur - s7a - 0.35), 3)

    c_json = json.dumps(cues)
    channel_json = json.dumps(CHANNEL_HANDLES["en"])
    seeded_js = js_seeded_fn(indent=6)
    ref_cel_js = js_ref_cel_helpers(indent=6)

    return f"""<!doctype html>
<html lang="en">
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
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{
        width: {w_px}px;
        height: {h_px}px;
        overflow: hidden;
        background: #b84b14;
        font-family: "MontserratCap", sans-serif;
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
      .top-callout {{
        position: absolute;
        top: 168px;
        left: 0;
        width: 100%;
        display: flex;
        flex-direction: column;
        align-items: center;
        text-align: center;
      }}
      /* Reference video1..4 Style A: floating black-stroked display callouts (zero bulky boxes) */
      .tag-sm {{
        font-size: 22px;
        font-weight: 800;
        letter-spacing: 1.5px;
        color: #fef3c7;
        paint-order: stroke fill;
        -webkit-text-stroke: 6px #0b0a0c;
        text-shadow: 0 3px 0 #0b0a0c;
      }}
      .tag-lg {{
        font-size: 48px;
        font-weight: 800;
        color: #facc15;
        paint-order: stroke fill;
        -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c, 0 10px 18px rgba(0, 0, 0, 0.45);
        line-height: 1.04;
      }}
      .callout-big {{
        display: inline-block;
        font-weight: 800;
        font-size: 48px;
        line-height: 1.06;
        color: #fbbf24;
        paint-order: stroke fill;
        -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c, 0 10px 18px rgba(0, 0, 0, 0.50);
      }}
      #badge-ff {{
        position: absolute;
        top: 118px;
        left: 50%;
        width: 112px;
        margin-left: -56px;
        height: 44px;
        border-radius: 22px;
        background: rgba(18, 22, 28, 0.88);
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
      #venera-timer {{
        position: absolute;
        top: 172px;
        left: 50%;
        width: 340px;
        margin-left: -170px;
        text-align: center;
      }}
      .timer-lbl {{
        font-size: 20px;
        color: #fed7aa;
        font-weight: 800;
        letter-spacing: 1px;
        paint-order: stroke fill;
        -webkit-text-stroke: 6px #0b0a0c;
      }}
      .timer-val {{
        font-size: 56px;
        font-weight: 800;
        color: #ffffff;
        paint-order: stroke fill;
        -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c;
        font-variant-numeric: tabular-nums;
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
        <!-- NOTE: Zero HUD cards during Shot 1 opening so frame 0 has no intro/title card -->
        <div id="badge-heat" class="clip top-callout" data-start="{s2}" data-duration="{d_s2}" data-track-index="1">
          <div id="badge-heat-inner">
            <div class="tag-lg" style="color:#fb923c;">465 °C</div>
            <div class="tag-sm">MELTS LEAD</div>
          </div>
        </div>

        <div id="badge-press" class="clip top-callout" data-start="{s3}" data-duration="{d_s3}" data-track-index="1">
          <div id="badge-press-inner">
            <div class="tag-lg" style="color:#f87171;">90× EARTH</div>
            <div class="tag-sm">CRUSHING PRESSURE</div>
          </div>
        </div>

        <div id="badge-ff" class="clip" data-start="{s4}" data-duration="{d_ff}" data-track-index="2" data-layout-allow-safe-zone>
          <span id="badge-ff-inner">&gt;&gt;</span>
        </div>

        <div id="venera-timer" class="clip" data-start="{s4t}" data-duration="{d_tm}" data-track-index="1">
          <div id="venera-timer-inner">
            <div class="timer-lbl">LANDER LIMIT</div>
            <div class="timer-val" id="timer-digits">00:00</div>
          </div>
        </div>

        <div id="badge-alt" class="clip top-callout" data-start="{round(s6 + 0.25, 3)}" data-duration="{d_s6}" data-track-index="1">
          <div id="badge-alt-inner">
            <div class="tag-lg" style="color:#fde047;">55 KM UP</div>
            <div class="tag-sm">ROOM TEMPERATURE</div>
          </div>
        </div>

        <div id="badge-city" class="clip top-callout" data-start="{s6b}" data-duration="{d_city}" data-track-index="1">
          <div id="badge-city-inner">
            <div class="callout-big">CLOUD CITY</div>
            <div class="tag-sm" style="color:#bae6fd;">BREATHING AIR = BALLOON</div>
          </div>
        </div>

        <div id="badge-acid" class="clip top-callout" data-start="{s7a}" data-duration="{d_acid}" data-track-index="1">
          <div id="badge-acid-inner">
            <div class="tag-lg" style="color:#facc15;">SULFURIC ACID</div>
            <div class="tag-sm" style="color:#fef08a;">H₂SO₄ CLOUDS</div>
          </div>
        </div>
      </div>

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
      popBadge("#badge-heat", {s2}, {d_s2});
      popBadge("#badge-press", {s3}, {d_s3});
      tl.fromTo("#badge-ff-inner", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.05 }}, {s4});
      tl.to("#badge-ff-inner", {{ opacity: 0, duration: 0.06 }}, {round(s4 + d_ff - 0.06, 3)});
      popBadge("#venera-timer", {s4t}, {d_tm});
      popBadge("#badge-alt", {round(s6 + 0.25, 3)}, {d_s6});
      popBadge("#badge-city", {s6b}, {d_city});
      popBadge("#badge-acid", {s7a}, {d_acid});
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
      renderer.toneMappingExposure = 1.05;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0xc2541a);
      scene.fog = new THREE.FogExp2(0xc2541a, 0.022);

      const camera = new THREE.PerspectiveCamera({cam_fov}, {w_px} / {h_px}, 0.2, 160);

      const rt = new THREE.WebGLRenderTarget({w_px}, {h_px}, {{
        type: THREE.HalfFloatType,
        samples: renderer.capabilities.isWebGL2 ? 4 : 0,
      }});
      const composer = new EffectComposer(renderer, rt);
      composer.addPass(new RenderPass(scene, camera));

      const bloomPass = new UnrealBloomPass(new THREE.Vector2({w_px}, {h_px}), 0.34, 0.45, 0.96);
      composer.addPass(bloomPass);

      const GradeShader = {{
        uniforms: {{ tDiffuse: {{ value: null }}, uWarmth: {{ value: 0.4 }} }},
        vertexShader: `varying vec2 vUv; void main() {{ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }}`,
        fragmentShader: `
          uniform sampler2D tDiffuse;
          uniform float uWarmth;
          varying vec2 vUv;
          void main() {{
            vec4 col = texture2D(tDiffuse, vUv);
            vec3 c = max(col.rgb, vec3(0.0));
            c = c * 1.03 + vec3(0.015, 0.012, 0.010);
            c += vec3(0.032, 0.010, -0.012) * clamp(uWarmth, 0.0, 1.0);
            gl_FragColor = vec4(c, col.a);
          }}
        `,
      }};
      const gradePass = new ShaderPass(GradeShader);
      composer.addPass(gradePass);
      composer.addPass(new OutputPass());

{seeded_js}
{ref_cel_js}
      const makeCelMesh = makeStyledMesh;

      // === Procedural Reference Textures ===
      function makeBasaltTex() {{
        const cv = document.createElement("canvas");
        cv.width = 512; cv.height = 512;
        const ctx = cv.getContext("2d");
        ctx.fillStyle = "#5c250e";
        ctx.fillRect(0, 0, 512, 512);
        for (let i = 0; i < 420; i++) {{
          ctx.fillStyle = i % 3 === 0 ? "rgba(217,119,6,0.22)" : "rgba(42,14,6,0.34)";
          ctx.beginPath();
          ctx.arc(seeded(i) * 512, seeded(i + 77) * 512, 3 + seeded(i + 15) * 14, 0, Math.PI * 2);
          ctx.fill();
        }}
        ctx.strokeStyle = "#fb923c";
        ctx.lineWidth = 4;
        for (let k = 0; k < 14; k++) {{
          ctx.beginPath();
          let x = seeded(k * 9) * 512, y = seeded(k * 13) * 512;
          ctx.moveTo(x, y);
          for (let s = 0; s < 5; s++) {{
            x += (seeded(k * 31 + s) - 0.5) * 90;
            y += (seeded(k * 43 + s) - 0.5) * 90;
            ctx.lineTo(x, y);
          }}
          ctx.stroke();
        }}
        const tex = new THREE.CanvasTexture(cv);
        tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
        tex.repeat.set(6, 6);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }}

      function makeWallTex(withStencil = false) {{
        // Clean video4-style bedroom painted plaster + wainscoting + @cosmos-en stencil
        return makePlasterWallTex("#ded4c3", "#b89f7d", withStencil ? CHANNEL_HANDLE : "");
      }}

      function makeArmorTex(withStencil = false) {{
        const cv = document.createElement("canvas");
        cv.width = 512; cv.height = 512;
        const ctx = cv.getContext("2d");
        ctx.fillStyle = "#475569";
        ctx.fillRect(0, 0, 512, 512);
        ctx.strokeStyle = "#1e293b";
        ctx.lineWidth = 6;
        ctx.strokeRect(12, 12, 488, 488);
        ctx.fillStyle = "#94a3b8";
        for (const bx of [28, 484]) {{
          for (const by of [28, 256, 484]) {{
            ctx.beginPath(); ctx.arc(bx, by, 7, 0, Math.PI * 2); ctx.fill();
          }}
        }}
        if (withStencil) {{
          ctx.save();
          ctx.globalAlpha = 0.15;
          ctx.fillStyle = "#e2e8f0";
          ctx.font = "bold 22px monospace";
          ctx.textAlign = "center";
          ctx.fillText(CHANNEL_HANDLE, 256, 444);
          ctx.restore();
        }}
        const tex = new THREE.CanvasTexture(cv);
        tex.colorSpace = THREE.SRGBColorSpace;
        return tex;
      }}

      // === Lighting ===
      const hemi = new THREE.HemisphereLight(0xffb36b, 0x6b2810, 1.05);
      scene.add(hemi);
      const sun = new THREE.DirectionalLight(0xffe0b2, 1.85);
      sun.position.set(10, 18, 12);
      sun.castShadow = true;
      sun.shadow.mapSize.set(1024, 1024);
      sun.shadow.camera.near = 2; sun.shadow.camera.far = 55;
      sun.shadow.camera.left = -14; sun.shadow.camera.right = 14;
      sun.shadow.camera.top = 14; sun.shadow.camera.bottom = -14;
      sun.shadow.bias = -0.0005;
      scene.add(sun);

      const lavaLight = new THREE.PointLight(0xff5500, 4.5, 22, 1.4);
      lavaLight.position.set(0, 0.8, 3.5);
      scene.add(lavaLight);

      // === LAYER A: Venus Ground Environment (descends out of frame during Shot 5 ascent) ===
      const groundGroup = new THREE.Group();
      scene.add(groundGroup);

      const basaltPlane = new THREE.Mesh(
        new THREE.CylinderGeometry(36, 36, 1.0, 48),
        celMat(0xffffff, {{ map: makeBasaltTex() }})
      );
      basaltPlane.position.y = -0.52;
      basaltPlane.receiveShadow = true;
      groundGroup.add(basaltPlane);

      // Jagged basalt rocks & distant glowing ridge
      for (let i = 0; i < 18; i++) {{
        const ang = (i / 18) * Math.PI * 2;
        const rad = 7.5 + seeded(i + 5) * 14.0;
        const h = 0.8 + seeded(i + 19) * 2.8;
        const rock = makeCelMesh(
          new THREE.DodecahedronGeometry(0.9 + seeded(i + 3) * 1.1, 0),
          celMat(i % 3 === 0 ? 0x7c2d12 : 0x5c220c),
          {{ inkThick: 0.03 }}
        );
        rock.position.set(Math.cos(ang) * rad, h * 0.35 - 0.1, Math.sin(ang) * rad);
        rock.scale.set(1.2, h * 0.65, 1.0);
        groundGroup.add(rock);
      }}

      // Molten lead puddle at pipe base (clear of window at z = 1.65)
      const leadPuddleMat = celMat(0xe2e8f0, {{ emissive: 0xf97316, emissiveIntensity: 0.45 }});
      const leadPuddle = makeCelMesh(new THREE.CylinderGeometry(0.9, 1.05, 0.10, 24), leadPuddleMat, {{ inkThick: 0.03 }});
      leadPuddle.position.set(3.55, 0.04, 1.65);
      leadPuddle.scale.set(0.01, 1.0, 0.01);
      groundGroup.add(leadPuddle);

      // === LAYER B: Golden Cloud Deck Environment (Shot 5-7 high altitude) ===
      const cloudDeckGroup = new THREE.Group();
      scene.add(cloudDeckGroup);
      const cloudPuffs = [];
      // Richer golden cloud positions wrapping background horizon + deck floor
      for (let i = 0; i < 28; i++) {{
        const cluster = new THREE.Group();
        const isDistant = i >= 16;
        const col = isDistant ? 0xfcd34d : (i % 2 === 0 ? 0xfef3c7 : 0xfde68a);
        const puffsN = 3 + (i % 3);
        for (let j = 0; j < puffsN; j++) {{
          const m = makeCelMesh(
            new THREE.SphereGeometry(1.4 + seeded(i * 7 + j) * 1.3, 18, 14),
            celMat(col),
            {{ inkThick: 0.025, cast: false }}
          );
          m.position.set((j - 1) * 1.5, seeded(i + j * 5) * 0.55, (seeded(i * 3 + j) - 0.5) * 1.2);
          m.scale.y = 0.62;
          cluster.add(m);
        }}
        const x = (seeded(i + 201) - 0.5) * 44;
        const z = -6 - seeded(i + 307) * 24;
        const y = isDistant ? (-1.0 + seeded(i + 409) * 8.5) : (-4.2 + (seeded(i + 409) - 0.5) * 3.5);
        cluster.position.set(x, y, z);
        cluster.userData = {{ baseX: x, speed: 0.35 + seeded(i + 9) * 0.45 }};
        cloudDeckGroup.add(cluster);
        cloudPuffs.push(cluster);
      }}

      // Distant cloud-city aerostat silhouettes
      for (let k = 0; k < 3; k++) {{
        const bgBalloon = makeCelMesh(
          new THREE.SphereGeometry(1.6, 18, 14),
          celMat(0xfef08a),
          {{ inkThick: 0.025, cast: false }}
        );
        bgBalloon.scale.set(1.25, 0.85, 1.0);
        bgBalloon.position.set(-12 + k * 12, 3.2 + (k % 2) * 2.4, -22 - k * 5);
        cloudDeckGroup.add(bgBalloon);
      }}

      // === LAYER C: Hero Bedroom Habitat Group (moves/rises in Shot 5, loops cleanly) ===
      const habGroup = new THREE.Group();
      scene.add(habGroup);

      // Room structural frame (sliced front cutaway, video4 wood floor + painted plaster walls!)
      const wallBackMat = celMat(0xffffff, {{ map: makeWallTex(true) }});
      const wallLeftMat = celMat(0xffffff, {{ map: makeWallTex(false) }});
      const wallRightMat = celMat(0xffffff, {{ map: makeWallTex(false) }});
      const floorMat = celMat(0xffffff, {{ map: makeWoodPlankTex("#b78c64", "#664938") }});
      const roofMat = celMat(0x94a3b8);

      const floorMesh = makeCelMesh(new RoundedBoxGeometry(5.6, 0.42, 4.4, 3, 0.08), floorMat);
      floorMesh.position.y = 0.21;
      habGroup.add(floorMesh);

      const backWall = makeCelMesh(new RoundedBoxGeometry(5.6, 3.8, 0.36, 3, 0.07), wallBackMat);
      backWall.position.set(0, 2.25, -2.02);
      habGroup.add(backWall);

      const leftWall = makeCelMesh(new RoundedBoxGeometry(0.36, 3.8, 4.4, 3, 0.07), wallLeftMat);
      leftWall.position.set(-2.62, 2.25, 0);
      habGroup.add(leftWall);

      // Right wall split around wide window opening so plant & window read clearly in Shot 6-7
      const rightBot = makeCelMesh(new RoundedBoxGeometry(0.36, 1.5, 4.4, 3, 0.06), wallRightMat);
      rightBot.position.set(2.62, 1.15, 0);
      habGroup.add(rightBot);

      const rightTop = makeCelMesh(new RoundedBoxGeometry(0.36, 0.75, 4.4, 3, 0.06), wallRightMat);
      rightTop.position.set(2.62, 3.78, 0);
      habGroup.add(rightTop);

      const rightBack = makeCelMesh(new RoundedBoxGeometry(0.36, 1.6, 0.72, 3, 0.05), wallRightMat);
      rightBack.position.set(2.62, 2.65, -1.84);
      habGroup.add(rightBack);

      const rightFront = makeCelMesh(new RoundedBoxGeometry(0.36, 1.6, 0.72, 3, 0.05), wallRightMat);
      rightFront.position.set(2.62, 2.65, 1.84);
      habGroup.add(rightFront);

      // Hinged casement glass window on wide right opening
      const winPivot = new THREE.Group();
      winPivot.position.set(2.62, 2.65, -1.42);
      habGroup.add(winPivot);

      const winFrame = makeCelMesh(
        new RoundedBoxGeometry(0.14, 1.50, 2.82, 2, 0.04),
        celMat(0x1e293b),
        {{ inkThick: 0.035 }}
      );
      winFrame.position.z = 1.42;
      winPivot.add(winFrame);

      const winGlass = new THREE.Mesh(
        new THREE.BoxGeometry(0.06, 1.24, 2.54),
        new THREE.MeshPhysicalMaterial({{ color: 0xbae6fd, transparent: true, opacity: 0.36, roughness: 0.1 }})
      );
      winGlass.position.z = 1.42;
      winPivot.add(winGlass);

      const roofMesh = makeCelMesh(new RoundedBoxGeometry(5.8, 0.36, 4.6, 3, 0.08), roofMat);
      roofMesh.position.set(0, 4.28, 0);
      habGroup.add(roofMesh);

      // Interior practical warm #FFB347 lamp light
      const interiorLight = new THREE.PointLight(0xffb347, 1.2, 9.5, 1.5);
      interiorLight.position.set(-1.3, 2.8, -0.4);
      habGroup.add(interiorLight);

      // Interior Furniture: Bed + Wooden Headboard + Charring Sheets + Wood Nightstand + Lamp + Suitcase + Plant
      const bedGroup = new THREE.Group();
      bedGroup.position.set(-0.65, 0.42, -0.45);
      habGroup.add(bedGroup);

      const bedBase = makeCelMesh(new RoundedBoxGeometry(2.55, 0.42, 1.72, 3, 0.08), celMat(0x8a674b));
      bedBase.position.y = 0.21;
      bedGroup.add(bedBase);

      const headBoard = makeCelMesh(new RoundedBoxGeometry(0.18, 0.96, 1.72, 2, 0.05), celMat(0x664938));
      headBoard.position.set(-1.22, 0.68, 0);
      bedGroup.add(headBoard);

      const sheetMat = celMat(0x3b82f6);
      const mattress = makeCelMesh(new RoundedBoxGeometry(2.38, 0.32, 1.56, 3, 0.09), sheetMat);
      mattress.position.y = 0.54;
      bedGroup.add(mattress);

      const pillowMat = celMat(0xf8fafc);
      const pillow = makeCelMesh(new RoundedBoxGeometry(0.62, 0.20, 1.12, 3, 0.08), pillowMat);
      pillow.position.set(-0.78, 0.76, 0);
      bedGroup.add(pillow);

      // Nightstand + Warm Lamp
      const stand = makeCelMesh(new RoundedBoxGeometry(0.86, 0.92, 0.86, 3, 0.07), celMat(0x78350f));
      stand.position.set(-1.95, 0.88, -1.35);
      habGroup.add(stand);

      const lampCone = makeCelMesh(new THREE.ConeGeometry(0.32, 0.44, 16), celMat(0xfde047, {{ emissive: 0xfbbf24, emissiveIntensity: 0.4 }}));
      lampCone.position.set(-1.95, 1.72, -1.35);
      habGroup.add(lampCone);

      // Suitcase half-unpacked (for "before you can unpack")
      const suitcase = makeCelMesh(new RoundedBoxGeometry(0.88, 0.34, 0.62, 3, 0.06), celMat(0x0284c7));
      suitcase.position.set(1.05, 0.59, 0.85);
      suitcase.rotation.y = -0.35;
      habGroup.add(suitcase);

      // Windowsill shelf + Potted Plant (Shot 6 lush green -> Shot 7 acid shrivel!)
      const sillShelf = makeCelMesh(new RoundedBoxGeometry(0.70, 0.12, 1.95, 2, 0.03), celMat(0x92400e), {{ inkThick: 0.03 }});
      sillShelf.position.set(2.26, 1.86, 0.0);
      habGroup.add(sillShelf);

      const plantGroup = new THREE.Group();
      plantGroup.position.set(2.16, 1.92, -0.05);
      habGroup.add(plantGroup);
      const pot = makeCelMesh(new THREE.CylinderGeometry(0.26, 0.19, 0.36, 14), celMat(0xd97706));
      pot.position.y = 0.18;
      plantGroup.add(pot);
      const leafMat = celMat(0x22c55e);
      const leaves = [];
      for (let i = 0; i < 6; i++) {{
        const a = (i / 6) * Math.PI * 2;
        const leaf = makeCelMesh(new THREE.SphereGeometry(0.24, 10, 8), leafMat, {{ inkThick: 0.045 }});
        leaf.scale.set(1.45, 0.45, 0.85);
        leaf.position.set(Math.cos(a) * 0.20, 0.46 + (i % 2) * 0.10, Math.sin(a) * 0.20);
        leaf.rotation.y = -a;
        leaf.rotation.z = 0.25;
        plantGroup.add(leaf);
        leaves.push(leaf);
      }}

      // === Stylized ~5.5 Head-Height Cartoon Human (video2/video4 proportions) ===
      const human = makeToonHuman(0xef4444, 0x334155);
      const charGroup = human.root;
      const head = human.head;
      const armL = human.armL;
      const armR = human.armR;
      const legL = human.legL;
      const legR = human.legR;
      charGroup.position.set(-0.25, 0.78, -0.45);
      habGroup.add(charGroup);

      // === Shot 1 Smoke Puffs (rising off bed corner without hiding character face) ===
      const smokePuffs = [];
      for (let i = 0; i < 10; i++) {{
        const sm = new THREE.Mesh(
          new THREE.SphereGeometry(0.14 + (i % 3) * 0.04, 10, 10),
          new THREE.MeshBasicMaterial({{ color: i % 2 === 0 ? 0xe7e5e4 : 0xa8a29e, transparent: true, opacity: 0.58 }})
        );
        habGroup.add(sm);
        smokePuffs.push(sm);
      }}

      // === Shot 2 Exterior Lead Pipe (mounted on solid front-right corner z=1.65) ===
      const pipeGroup = new THREE.Group();
      pipeGroup.position.set(2.85, 1.55, 1.65);
      habGroup.add(pipeGroup);

      const leadMat = celMat(0xcbd5e1, {{ emissive: 0x000000, emissiveIntensity: 0.0 }});
      const pipeFlange = makeCelMesh(new RoundedBoxGeometry(0.42, 0.42, 0.42, 2, 0.06), celMat(0xd97706));
      pipeFlange.position.set(-0.12, 0.72, 0);
      pipeGroup.add(pipeFlange);

      const pipeUpperPivot = new THREE.Group();
      pipeUpperPivot.position.set(0.05, 0.72, 0);
      pipeGroup.add(pipeUpperPivot);
      const pipeUpper = makeCelMesh(new THREE.CylinderGeometry(0.14, 0.14, 0.85, 14), leadMat);
      pipeUpper.rotation.z = Math.PI / 2;
      pipeUpper.position.x = 0.42;
      pipeUpperPivot.add(pipeUpper);

      const pipeLowerPivot = new THREE.Group();
      pipeLowerPivot.position.set(0.82, 0, 0);
      pipeUpperPivot.add(pipeLowerPivot);
      const pipeLower = makeCelMesh(new THREE.CylinderGeometry(0.13, 0.12, 1.05, 14), leadMat);
      pipeLower.position.y = -0.52;
      pipeLowerPivot.add(pipeLower);

      const moltenDrops = [];
      for (let i = 0; i < 5; i++) {{
        const dr = makeCelMesh(
          new THREE.SphereGeometry(0.10, 10, 10),
          celMat(0xfde047, {{ emissive: 0xf97316, emissiveIntensity: 0.85 }}),
          {{ inkThick: 0.04 }}
        );
        habGroup.add(dr);
        moltenDrops.push(dr);
      }}

      // === Shot 3 Crushing Atmospheric Pressure Arrows ===
      const pressArrows = new THREE.Group();
      habGroup.add(pressArrows);
      function makeArrow(col) {{
        const g = new THREE.Group();
        const shaft = makeCelMesh(new THREE.CylinderGeometry(0.14, 0.14, 1.05, 12), celMat(col, {{ emissive: 0xef4444, emissiveIntensity: 0.35 }}));
        const tip = makeCelMesh(new THREE.ConeGeometry(0.36, 0.62, 12), celMat(col, {{ emissive: 0xef4444, emissiveIntensity: 0.45 }}));
        tip.position.y = -0.75; tip.rotation.x = Math.PI;
        g.add(shaft, tip);
        return g;
      }}
      const pArrTop = makeArrow(0xef4444); pArrTop.position.set(0, 6.2, 0);
      const pArrLeft = makeArrow(0xef4444); pArrLeft.position.set(-4.6, 2.3, 0); pArrLeft.rotation.z = Math.PI / 2;
      const pArrRight = makeArrow(0xef4444); pArrRight.position.set(4.6, 2.3, 0); pArrRight.rotation.z = -Math.PI / 2;
      pressArrows.add(pArrTop, pArrLeft, pArrRight);
      pressArrows.visible = false;

      // === Shot 4 Thick Armour Plates + Crack Glow Overlay ===
      const armorGroup = new THREE.Group();
      habGroup.add(armorGroup);
      const armorMat = celMat(0xffffff, {{ map: makeArmorTex(true) }});
      const armorPlainMat = celMat(0xffffff, {{ map: makeArmorTex(false) }});
      const armorLeft = makeCelMesh(new RoundedBoxGeometry(0.45, 4.1, 4.8, 3, 0.08), armorPlainMat);
      armorLeft.position.set(-3.05, 2.3, 0);
      const armorRoof = makeCelMesh(new RoundedBoxGeometry(6.3, 0.48, 5.0, 3, 0.08), armorPlainMat);
      armorRoof.position.set(0, 4.68, 0);
      const armorSkirt = makeCelMesh(new RoundedBoxGeometry(6.2, 0.85, 0.42, 3, 0.06), armorMat);
      armorSkirt.position.set(0, 0.48, 2.32);
      armorGroup.add(armorLeft, armorRoof, armorSkirt);

      // Glowing heat cracks across armor skirt & left plate
      const crackMat = new THREE.MeshBasicMaterial({{ color: 0xff6b1a }});
      const crackMeshes = [];
      for (const [cx, cy, cz, rx, ry, rz] of [
        [-1.3, 0.55, 2.55, 0, 0, 0.42],
        [0.85, 0.48, 2.55, 0, 0, -0.52],
        [-3.30, 2.4, 0.4, 0.35, Math.PI / 2, 0.25],
      ]) {{
        const cr = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.06, 0.05), crackMat);
        cr.position.set(cx, cy, cz);
        cr.rotation.set(rx, ry, rz);
        armorGroup.add(cr);
        crackMeshes.push(cr);
      }}

      // === Shot 5-7 Giant Air-Filled Balloon Envelope (compact & fully framed inside 9:16!) ===
      const balloonGroup = new THREE.Group();
      balloonGroup.position.set(0, 4.95, 0);
      habGroup.add(balloonGroup);

      // Outer white/gold shell sliced cleanly facing the front-right 3/4 camera (+X, +Z)
      const envOuter = makeCelMesh(
        new THREE.SphereGeometry(2.45, 28, 20, Math.PI * 0.78, Math.PI * 1.24, 0, Math.PI * 0.92),
        celMat(0xf8fafc, {{ side: THREE.DoubleSide }}),
        {{ inkThick: 0.025 }}
      );
      envOuter.scale.set(1.18, 0.88, 1.0);
      envOuter.position.y = 3.15;
      balloonGroup.add(envOuter);

      // Thick golden cross-section rim framing the sliced front cutaway opening
      const envRim = new THREE.Mesh(
        new THREE.TorusGeometry(2.30, 0.12, 12, 36),
        celMat(0xf59e0b)
      );
      envRim.scale.set(1.16, 0.88, 1.0);
      envRim.position.set(0.35, 3.15, 0.55);
      envRim.rotation.y = 0.52;
      balloonGroup.add(envRim);

      // Inner blue breathable N2+O2 gas pocket + glowing rising buoyancy arrows clearly visible in cutaway!
      const envGas = new THREE.Mesh(
        new THREE.SphereGeometry(2.08, 24, 18),
        new THREE.MeshBasicMaterial({{ color: 0x38bdf8, transparent: true, opacity: 0.48 }})
      );
      envGas.scale.set(1.10, 0.82, 0.82);
      envGas.position.set(-0.08, 3.15, -0.05);
      balloonGroup.add(envGas);

      const liftArrows = [];
      for (let i = 0; i < 6; i++) {{
        const ar = makeArrow(0x0ea5e9);
        ar.rotation.x = Math.PI; // point UP!
        ar.scale.setScalar(0.65);
        ar.position.set((i - 2.5) * 0.62, 2.3, 0.75 + (i % 2) * 0.35);
        balloonGroup.add(ar);
        liftArrows.push(ar);
      }}

      // 4 Tether cables down to roof armor
      for (const [tx, tz] of [[-2.1, -1.6], [2.1, -1.6], [-2.1, 1.6], [2.1, 1.6]]) {{
        const cable = makeCelMesh(new THREE.CylinderGeometry(0.045, 0.045, 2.0, 8), celMat(0x94a3b8), {{ inkThick: 0.05 }});
        cable.position.set(tx * 0.78, 0.42, tz * 0.72);
        cable.rotation.z = tx > 0 ? 0.25 : -0.25;
        cable.rotation.x = tz > 0 ? -0.20 : 0.20;
        balloonGroup.add(cable);
      }}

      // === Shot 7 Yellow Sulfuric Acid Droplets drifting through open window ===
      const acidDrops = [];
      for (let i = 0; i < 16; i++) {{
        const ad = makeCelMesh(
          new THREE.SphereGeometry(0.11 + (i % 3) * 0.03, 10, 10),
          celMat(0xfacc15, {{ emissive: 0xeab308, emissiveIntensity: 0.65 }}),
          {{ inkThick: 0.06 }}
        );
        ad.scale.set(0.85, 1.25, 0.85);
        habGroup.add(ad);
        acidDrops.push(ad);
      }}

      // Helpers
      const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
      const lerp = (a, b, t) => a + (b - a) * clamp(t, 0, 1);
      const smoother = (t) => {{
        const x = clamp(t, 0, 1);
        return x * x * x * (x * (x * 6 - 15) + 10);
      }};
      const colLerp = (c1, c2, t) => new THREE.Color(c1).lerp(new THREE.Color(c2), clamp(t, 0, 1));

      function renderAt(t) {{
        // Reset dynamic per-frame states cleanly for random-access hf-seek scrubbing!
        // 1. Environment color transitions (Surface orange -> Golden Cloud Deck -> Loop warm amber)
        let skyMix = 0.0; // 0 = hot orange Venus surface, 1 = golden 55km cloud deck
        if (t >= CUES.s5 && t < CUES.s6) {{
          skyMix = smoother((t - CUES.s5 - 0.6) / Math.max(0.6, CUES.s6 - CUES.s5 - 0.6));
        }} else if (t >= CUES.s6) {{
          skyMix = 1.0;
          if (t > CUES.duration - 0.9) {{
            // Seamless end-to-start loop warm transition
            skyMix = 1.0 - 0.72 * smoother((t - (CUES.duration - 0.9)) / 0.9);
          }}
        }}
        const skyCol = colLerp(0xc2541a, 0xf6c453, skyMix);
        scene.background.copy(skyCol);
        scene.fog.color.copy(skyCol);
        scene.fog.density = lerp(0.022, 0.012, skyMix);
        gradePass.uniforms.uWarmth.value = lerp(0.55, 0.12, skyMix);
        hemi.color.copy(colLerp(0xff9e5e, 0xfffbeb, skyMix));
        hemi.groundColor.copy(colLerp(0x6b2810, 0x92400e, skyMix));

        // 2. Habitat vertical ascent (grounded -> climbing fast -> buoyant gentle bob in clouds)
        let ascY = 0;
        if (t >= CUES.s5 + 0.55 && t < CUES.s6) {{
          ascY = smoother((t - (CUES.s5 + 0.55)) / Math.max(0.6, CUES.s6 - (CUES.s5 + 0.55))) * 34.0;
        }} else if (t >= CUES.s6) {{
          ascY = 34.0 + Math.sin((t - CUES.s6) * 1.4) * 0.28;
        }}
        habGroup.position.y = ascY;
        groundGroup.visible = ascY < 28.0;
        cloudDeckGroup.position.y = ascY - lerp(30.0, 0.0, skyMix);
        cloudDeckGroup.visible = skyMix > 0.05;
        for (const cl of cloudPuffs) {{
          cl.position.x = ((cl.userData.baseX + t * cl.userData.speed + 24) % 48) - 24;
        }}

        // 3. Wall heat glow + Bed sheet charring + Smoke puffs (Shot 1 & Shot 4 overheat)
        let wallHeat = 0.0;
        if (t < CUES.s4) {{
          wallHeat = lerp(0.55, 0.95, clamp(t / 3.5, 0, 1));
        }} else if (t < CUES.s5) {{
          wallHeat = lerp(0.35, 0.85, clamp((t - CUES.s4_timer) / 3.5, 0, 1));
        }} else if (t >= CUES.duration - 0.8) {{
          wallHeat = lerp(0.0, 0.45, (t - (CUES.duration - 0.8)) / 0.8);
        }}
        wallBackMat.emissive.setHex(0xef4444); wallBackMat.emissiveIntensity = wallHeat * 0.55;
        wallLeftMat.emissive.setHex(0xef4444); wallLeftMat.emissiveIntensity = wallHeat * 0.55;
        wallRightMat.emissive.setHex(0xef4444); wallRightMat.emissiveIntensity = wallHeat * 0.55;
        sheetMat.color.copy(colLerp(0x3b82f6, 0x451a03, t < CUES.s5 ? clamp(0.55 + t * 0.14, 0, 0.95) : 0.0));
        interiorLight.intensity = t >= CUES.s6 ? 2.4 : (t >= CUES.s4 ? 0.9 : 0.5);

        for (let i = 0; i < smokePuffs.length; i++) {{
          const active = t < CUES.s5 + 0.5;
          const sm = smokePuffs[i];
          sm.visible = active;
          if (active) {{
            const cyc = ((t * 0.85 + i * 0.21) % 1.0);
            sm.position.set(-1.35 + Math.sin(t * 2 + i) * 0.35, 0.95 + cyc * 1.9, -0.35 + Math.cos(i) * 0.3);
            sm.scale.setScalar(0.55 + cyc * 0.95);
            sm.material.opacity = (1.0 - cyc) * 0.55;
          }}
        }}

        // 4. Shot 2 Lead Pipe Droop + Molten Drips + Puddle growth (hidden once airborne)
        pipeGroup.visible = t < CUES.s5;
        let droop = 0.0;
        if (t >= CUES.s2) {{
          droop = smoother((t - CUES.s2 - 0.5) / Math.max(1.0, CUES.s3 - CUES.s2 - 1.2));
        }}
        pipeUpperPivot.rotation.z = -droop * 0.58;
        pipeLowerPivot.rotation.z = -droop * 0.68;
        leadMat.emissive.setHex(0xf97316);
        leadMat.emissiveIntensity = t >= CUES.s2 && t < CUES.s5 ? lerp(0.15, 0.85, droop) : 0.0;
        const puddleScale = t >= CUES.s2 + 1.2 ? clamp((t - (CUES.s2 + 1.2)) / 3.2, 0.05, 1.15) : 0.01;
        leadPuddle.scale.set(puddleScale, 1.0, puddleScale);
        for (let i = 0; i < moltenDrops.length; i++) {{
          const dr = moltenDrops[i];
          dr.visible = t >= CUES.s2 + 0.8 && t < CUES.s4 && droop > 0.2;
          if (dr.visible) {{
            const cyc = ((t * 1.5 + i * 0.2) % 1.0);
            dr.position.set(3.65 - droop * 0.40, lerp(1.30, 0.12, cyc * cyc), 1.65);
          }}
        }}

        // 5. Shot 3 Pressure Buckling & Arrow Surge
        let buckle = 0.0;
        if (t >= CUES.s3 && t < CUES.s4) {{
          buckle = smoother((t - CUES.s3) / Math.max(0.8, CUES.s4 - CUES.s3 - 0.4));
        }} else if (t >= CUES.s4 && t < CUES.s4 + 0.35) {{
          buckle = 1.0 - smoother((t - CUES.s4) / 0.35);
        }}
        pressArrows.visible = t >= CUES.s3 && t < CUES.s4;
        if (pressArrows.visible) {{
          const pulse = Math.sin(t * 10) * 0.18;
          pArrTop.position.y = lerp(6.4, 4.95, buckle) + pulse;
          pArrLeft.position.x = lerp(-4.7, -3.55, buckle) - pulse;
          pArrRight.position.x = lerp(4.7, 3.55, buckle) + pulse;
        }}
        leftWall.rotation.z = -buckle * 0.12;
        rightBot.rotation.z = buckle * 0.10;
        rightTop.rotation.z = buckle * 0.14;
        roofMesh.position.y = 4.28 - buckle * 0.45;
        roofMesh.scale.y = 1.0 + buckle * 0.15;

        // 6. Shot 4 Armour Slam + Venera Timer + Fracture Cracks
        armorGroup.visible = t >= CUES.s4;
        if (armorGroup.visible) {{
          const slamL = clamp((t - CUES.s4) / 0.26, 0, 1);
          const slamR = clamp((t - (CUES.s4 + 0.40)) / 0.26, 0, 1);
          const slamS = clamp((t - (CUES.s4 + 0.80)) / 0.26, 0, 1);
          armorLeft.position.x = lerp(-8.5, -2.92, smoother(slamL));
          armorRoof.position.y = lerp(10.0, 4.65, smoother(slamR));
          armorSkirt.position.z = lerp(7.5, 2.28, smoother(slamS));
          const crackOn = t >= CUES.s4_timer + 1.5 && t < CUES.s6;
          for (const cr of crackMeshes) {{
            cr.visible = crackOn;
            cr.scale.x = crackOn ? clamp((t - (CUES.s4_timer + 1.5)) / 1.4, 0.1, 1.0) : 0.01;
          }}
        }}
        const timerEl = document.getElementById("timer-digits");
        if (timerEl && t >= CUES.s4_timer && t < CUES.s5) {{
          const prog = clamp((t - CUES.s4_timer) / Math.max(1.0, CUES.s5 - CUES.s4_timer - 0.35), 0, 1);
          const minsTotal = Math.round(prog * 120);
          const hh = String(Math.floor(minsTotal / 60)).padStart(2, "0");
          const mm = String(minsTotal % 60).padStart(2, "0");
          timerEl.textContent = `${{hh}}:${{mm}}`;
          timerEl.style.color = minsTotal >= 115 ? "#ef4444" : "#ffffff";
        }}

        // 7. Shot 5-7 Balloon Inflation & Cutaway Buoyancy Arrows
        balloonGroup.visible = t >= CUES.s5;
        if (balloonGroup.visible) {{
          const inf = clamp((t - CUES.s5) / 0.65, 0, 1);
          const bounce = inf < 1 ? Math.sin(inf * Math.PI * 0.7) * 1.12 : 1.0;
          balloonGroup.scale.setScalar(clamp(bounce, 0.05, 1.12));
          for (let i = 0; i < liftArrows.length; i++) {{
            const cyc = ((t * 1.2 + i * 0.18) % 1.0);
            liftArrows[i].position.y = lerp(1.75, 4.35, cyc);
          }}
        }}

        // 8. Shot 6-7 Window + Potted Plant + Sulfuric Acid Droplets + Character Reaction
        let winAngle = 0;
        if (t >= CUES.s7_speech && t < CUES.duration - 1.35) {{
          winAngle = smoother((t - CUES.s7_speech) / 0.55) * 1.32;
        }} else if (t >= CUES.duration - 1.35) {{
          // Slowly close window cleanly into seamless loop
          winAngle = (1.0 - smoother((t - (CUES.duration - 1.35)) / 1.15)) * 1.32;
        }}
        winPivot.rotation.y = winAngle;

        let shrivel = 0;
        if (t >= CUES.s7_acid) {{
          shrivel = smoother((t - CUES.s7_acid) / 0.85);
        }}
        leafMat.color.copy(colLerp(0x22c55e, 0x713f12, shrivel));
        for (let i = 0; i < leaves.length; i++) {{
          leaves[i].rotation.z = lerp(0.25, -0.75, shrivel);
          leaves[i].scale.set(lerp(1.45, 0.65, shrivel), lerp(0.45, 0.25, shrivel), lerp(0.85, 0.5, shrivel));
        }}

        for (let i = 0; i < acidDrops.length; i++) {{
          const active = t >= CUES.s7_speech + 0.5 && t < CUES.duration - 0.5;
          const ad = acidDrops[i];
          ad.visible = active;
          if (active) {{
            const cyc = ((t * 1.05 + i * 0.11) % 1.0);
            ad.position.set(lerp(3.8, 1.55, cyc), lerp(3.1, 2.0, cyc) + Math.sin(cyc * 5 + i) * 0.14, (seeded(i + 51) - 0.5) * 1.1);
          }}
        }}

        // Character animations across shots (~5.5 HH toon human sitting on bed -> standing at window)
        if (t < CUES.s4) {{
          // Sweating / bracing panic
          armL.rotation.z = -0.7 + Math.sin(t * 9.0) * 0.45;
          armR.rotation.z = 0.7 - Math.sin(t * 9.0) * 0.45;
          head.rotation.y = Math.sin(t * 4.5) * 0.22;
          legL.rotation.x = -1.1; legR.rotation.x = -1.1;
          charGroup.position.set(-0.25, 0.78, -0.45);
        }} else if (t < CUES.s6) {{
          // Holding tight during armor + launch
          armL.rotation.z = -0.3; armR.rotation.z = 0.3;
          head.rotation.y = 0;
          legL.rotation.x = -1.1; legR.rotation.x = -1.1;
          charGroup.position.set(-0.25, 0.78 + Math.sin(t * 18) * 0.04, -0.45);
        }} else if (t < CUES.s7) {{
          // Relaxed chill posture in Cloud City
          armL.rotation.z = -0.25; armR.rotation.z = 0.25;
          head.rotation.y = Math.sin(t * 1.1) * 0.18;
          legL.rotation.x = -1.1; legR.rotation.x = -1.1;
          charGroup.position.set(-0.25, 0.76, -0.45);
        }} else {{
          // Stands near right window to open/watch plant shrivel/close
          armL.rotation.z = -0.2;
          armR.rotation.z = t >= CUES.s7_speech && t < CUES.duration - 0.4 ? 1.15 : 0.35;
          head.rotation.y = 0.65;
          legL.rotation.x = 0.0; legR.rotation.x = 0.0;
          charGroup.position.set(0.95, 0.42, -0.25);
        }}

        // 9. Continuous 3/4 Perspective Camera Choreography (always open front cutaway, zero blocked walls, seamless loop!)
        let camX = 7.4, camY = 4.2, camZ = 9.4, lookX = 0.0, lookY = ascY + 2.1, lookZ = 0.0;
        if (t < CUES.s2) {{
          const p = clamp(t / Math.max(0.5, CUES.s2), 0, 1);
          camX = lerp(7.4, 6.2, p);
          camY = lerp(4.2, 3.6, p);
          camZ = lerp(9.4, 7.8, p);
        }} else if (t < CUES.s2 + 0.35) {{
          // 10-frame whip-orbit to melting lead pipe (clear of window, z=1.65)!
          const p = smoother((t - CUES.s2) / 0.35);
          camX = lerp(6.2, 5.9, p);
          camY = lerp(3.6, 2.25, p);
          camZ = lerp(7.8, 4.9, p);
          lookX = lerp(0.0, 2.95, p);
          lookY = lerp(ascY + 2.1, ascY + 1.05, p);
          lookZ = lerp(0.0, 1.45, p);
        }} else if (t < CUES.s3) {{
          const p = clamp((t - (CUES.s2 + 0.35)) / Math.max(0.5, CUES.s3 - (CUES.s2 + 0.35)), 0, 1);
          camX = lerp(5.9, 6.2, p);
          camY = lerp(2.25, 1.95, p);
          camZ = lerp(4.9, 5.3, p);
          lookX = 2.95; lookY = ascY + 1.05; lookZ = 1.45;
        }} else if (t < CUES.s3 + 0.32) {{
          // Whip back to open front-right 3/4 pressure buckle (never behind solid leftWall!)
          const p = smoother((t - CUES.s3) / 0.32);
          camX = lerp(6.2, 6.8, p);
          camY = lerp(1.95, 4.6, p);
          camZ = lerp(5.3, 10.6, p);
          lookX = lerp(2.95, 0.0, p);
          lookY = lerp(ascY + 1.05, ascY + 2.2, p);
          lookZ = lerp(1.45, 0.0, p);
        }} else if (t < CUES.s4) {{
          const p = clamp((t - (CUES.s3 + 0.32)) / Math.max(0.5, CUES.s4 - (CUES.s3 + 0.32)), 0, 1);
          camX = lerp(6.8, 7.6, p);
          camY = lerp(4.6, 4.1, p);
          camZ = lerp(10.6, 9.6, p);
        }} else if (t < CUES.s5) {{
          // Shot 4 armor slam & Venera timer (clear view of front armor skirt + @cosmos-en stencil + cracks!)
          const p = clamp((t - CUES.s4) / Math.max(0.5, CUES.s5 - CUES.s4), 0, 1);
          camX = lerp(7.6, 6.2, smoother(p));
          camY = lerp(4.1, 3.8, p);
          camZ = lerp(9.6, 9.8, p);
        }} else if (t < CUES.s6) {{
          // Shot 5 balloon launch pull-back tracking ascent cleanly inside frame!
          const p = smoother((t - CUES.s5) / Math.max(0.5, CUES.s6 - CUES.s5));
          camX = lerp(6.2, 9.2, p);
          camY = ascY + lerp(3.8, 5.4, p);
          camZ = lerp(9.8, 15.2, p);
          lookY = ascY + lerp(2.2, 4.3, p);
        }} else if (t < CUES.s7) {{
          // Shot 6 cloud city dual cutaway orbit (full balloon cutaway + cozy bedroom + clouds!)
          const p = clamp((t - CUES.s6) / Math.max(0.5, CUES.s7 - CUES.s6), 0, 1);
          camX = lerp(9.2, 7.8, smoother(p));
          camY = ascY + lerp(5.4, 4.7, p);
          camZ = lerp(15.2, 13.8, p);
          lookY = ascY + lerp(4.3, 4.0, p);
        }} else if (t < CUES.duration - 1.1) {{
          // Shot 7 close-up straight into open front cutaway framing character + wide window + plant + yellow H2SO4 droplets!
          const p = smoother((t - CUES.s7) / Math.max(0.5, CUES.duration - 1.1 - CUES.s7));
          camX = lerp(7.8, 2.6, p);
          camY = ascY + lerp(4.7, 2.85, p);
          camZ = lerp(13.8, 6.9, p);
          lookX = lerp(0.0, 1.45, p);
          lookY = ascY + lerp(4.0, 2.25, p);
          lookZ = lerp(0.0, -0.05, p);
        }} else {{
          // Final 1.1s smooth glide back to exact Shot 1 3/4 framing (camX=7.4, camY=4.2, camZ=9.4) for seamless loop!
          const p = smoother((t - (CUES.duration - 1.1)) / 1.1);
          camX = lerp(2.6, 7.4, p);
          camY = ascY + lerp(2.85, 4.2, p);
          camZ = lerp(6.9, 9.4, p);
          lookX = lerp(1.45, 0.0, p);
          lookY = ascY + lerp(2.25, 2.1, p);
          lookZ = lerp(-0.05, 0.0, p);
        }}

        // 8-frame camera impact shake on Armor Slam hits
        let sx = 0, sy = 0;
        for (const tHit of [CUES.s4 + 0.25, CUES.s4 + 0.65, CUES.s4 + 1.05]) {{
          if (t >= tHit && t <= tHit + 0.24) {{
            const f = Math.round(t * 30);
            const env = 1.0 - (t - tHit) / 0.24;
            sx = ((f % 2 === 0) ? 1 : -1) * 0.18 * env;
            sy = ((f % 3 === 0) ? 1 : -1) * 0.16 * env;
          }}
        }}

        // Continuous video1..4 parallax drift (fades cleanly to 0 at t=0 and t=duration for seamless loop, prevents static >=4f holds!)
        const loopEnv = Math.sin(Math.PI * clamp(t / Math.max(1.0, CUES.duration), 0, 1));
        const orbDrift = Math.sin(t * 1.45) * 0.48 * loopEnv;
        const vertDrift = Math.cos(t * 1.15) * 0.16 * loopEnv;
        const zoomDrift = Math.sin(t * 0.85) * 0.32 * loopEnv;

        camera.position.set(camX + sx + orbDrift, camY + sy + vertDrift, camZ + zoomDrift);
        camera.lookAt(lookX, lookY, lookZ);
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


def build_en(resolution: str = "720p", aspect: str = "9:16") -> None:
    COMP_DIR.mkdir(parents=True, exist_ok=True)
    sync_assets()
    cues, words = load_timing_en()
    groups = build_caption_groups(words, "en", cues["duration"], cadence_mode="reference_tight")

    cap_html = make_captions_html(groups, aspect=aspect)
    idx_html = make_index_html(cues, resolution=resolution, aspect=aspect)
    ok, errs = validate_composition_against_ref_style(idx_html, cap_html, style="A")
    if not ok:
        raise RuntimeError(f"venus_bedroom failed video1..5 style lock: {errs}")

    (COMP_DIR / "captions.html").write_text(cap_html, encoding="utf-8")
    (HF_DIR / "index.html").write_text(idx_html, encoding="utf-8")
    (ROOT / "caption_groups_en.json").write_text(json.dumps(groups, ensure_ascii=False, indent=2), encoding="utf-8")
    (ROOT / "cues_en.json").write_text(json.dumps(cues, indent=2), encoding="utf-8")
    w_px, h_px = resolve_dimensions(resolution=resolution, aspect=aspect)
    print(f"[venus_bedroom/en] Built HF project: {w_px}x{h_px} ({aspect} {resolution}), dur={cues['duration']}s, caps={len(groups)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build HyperFrames composition for venus_bedroom.")
    ap.add_argument("--resolution", choices=["720p", "1080p"], default="720p")
    ap.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    args = ap.parse_args()
    build_en(resolution=args.resolution, aspect=args.aspect)


if __name__ == "__main__":
    main()
