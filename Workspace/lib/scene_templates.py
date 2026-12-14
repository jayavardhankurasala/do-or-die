"""Reusable video1..5 Style A 3D cutaway scene & captions generator for any new Studio UI/CLI episode."""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

from lib.captions import build_caption_groups
from lib.paths import FONTS_DIR, SHARED_VENDOR_DIR
from lib.ref_style import js_ref_cel_helpers, validate_composition_against_ref_style
from lib.scene_js import js_seeded_fn, resolve_dimensions

CHANNEL_HANDLES = {"en": "@cosmos-en", "hi": "@gamma-hin", "te": "@cosmos-tel"}
FONT_BY_LANG = {
    "en": ("MontserratCap", "Montserrat-ExtraBold.ttf"),
    "hi": ("DevanagariCap", "NotoSansDevanagari-ExtraBold.ttf"),
    "te": ("TeluguCap", "NotoSansTelugu-ExtraBold.ttf"),
}


def build_styled_captions_html(groups: list[dict], lang: str, aspect: str = "9:16") -> str:
    """Build video1..4 Style A kinetic captions (31.5% bottom, 9px #0b0a0c stroke, 1-2f bounce)."""
    ff, ffile = FONT_BY_LANG.get(lang, FONT_BY_LANG["en"])
    is_indic = lang in ("hi", "te")
    is_landscape = aspect == "16:9"
    cap_bottom = "14%" if is_landscape else "31.5%"
    cap_max_w = 980 if is_landscape else 616
    cap_w, cap_h = (1280, 720) if is_landscape else (720, 1280)

    clips, tweens = [], []
    for idx, g in enumerate(groups):
        cid = f"cap_{idx:03d}"
        s, e = float(g["start"]), float(g["end"])
        d = round(max(0.16, e - s), 3)
        fsize = (42 if is_indic else 45) if len(g["text"]) <= 13 else (36 if is_indic else 39)
        clips.append(
            f'    <div id="{cid}" class="clip cap-group" data-start="{s}" data-duration="{d}" data-layout-allow-safe-zone>\n'
            f'      <span id="{cid}_txt" class="cap-text" style="font-size:{fsize}px">{html.escape(g["text"], quote=False)}</span>\n'
            f"    </div>"
        )
        sel = json.dumps(f"#{cid}_txt")
        tweens.append(
            f'    tl.fromTo({sel}, {{ scale: 0.84, opacity: 0 }}, {{ scale: 1.07, opacity: 1, duration: 0.033, ease: "power2.out" }}, {s});\n'
            f'    tl.to({sel}, {{ scale: 1.0, duration: 0.033, ease: "power2.inOut" }}, {round(s + 0.033, 4)});\n'
            f'    tl.set({sel}, {{ opacity: 0, visibility: "hidden" }}, {round(max(s + 0.08, e - 0.005), 4)});'
        )

    return f"""<template>
  <style>
    @font-face {{
      font-family: "{ff}";
      src: url("assets/fonts/{ffile}") format("truetype");
      font-weight: 800;
    }}
    #root {{ position: absolute; inset: 0; pointer-events: none; overflow: visible; font-family: "{ff}", sans-serif; }}
    .cap-group {{
      position: absolute; left: 0; width: 100%; bottom: {cap_bottom}; transform: translateY(50%);
      display: flex; justify-content: center; align-items: center; text-align: center; padding: 6px 52px;
    }}
    .cap-text {{
      display: inline-block; opacity: 0; font-family: "{ff}", sans-serif; font-weight: 800;
      line-height: {"1.28" if is_indic else "1.08"}; color: #ffffff;
      letter-spacing: {"normal" if is_indic else "-0.02em"};
      paint-order: stroke fill; -webkit-text-stroke: 9px #0b0a0c;
      text-shadow: 0 4px 0 #0b0a0c, 0 7px 14px rgba(0, 0, 0, 0.55);
      max-width: {cap_max_w}px; white-space: normal;
    }}
  </style>
  <div id="root" data-composition-id="captions" data-width="{cap_w}" data-height="{cap_h}">
{chr(10).join(clips)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tweens)}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""


def build_styled_generic_project(
    hf_dir: Path,
    *,
    lang: str,
    hook_title: str,
    words: list[dict],
    duration_s: float,
    resolution: str = "720p",
    aspect: str = "9:16",
) -> tuple[Path, Path]:
    """Generate a complete video1..5 Style A 3D cel-shaded cutaway HyperFrames project from any script."""
    comp_dir = hf_dir / "compositions"
    comp_dir.mkdir(parents=True, exist_ok=True)
    if SHARED_VENDOR_DIR.exists():
        dst_v = hf_dir / "assets" / "vendor"
        dst_v.mkdir(parents=True, exist_ok=True)
        shutil.copytree(SHARED_VENDOR_DIR, dst_v, dirs_exist_ok=True)
    dst_f = hf_dir / "assets" / "fonts"
    dst_f.mkdir(parents=True, exist_ok=True)
    _, ffile = FONT_BY_LANG.get(lang, FONT_BY_LANG["en"])
    for fname in ("Montserrat-ExtraBold.ttf", ffile):
        src = FONTS_DIR / fname
        if src.exists():
            shutil.copy2(src, dst_f / fname)

    (hf_dir / "hyperframes.json").write_text(
        json.dumps(
            {
                "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
                "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
                "media": {"autoProxy": True},
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    groups = build_caption_groups(words, lang, duration_s, cadence_mode="reference_tight")
    captions_html = build_styled_captions_html(groups, lang, aspect=aspect)

    w_px, h_px = resolve_dimensions(resolution=resolution, aspect=aspect)
    is_landscape = aspect == "16:9"
    base_w, base_h = (1280, 720) if is_landscape else (720, 1280)
    hud_scale = w_px / base_w
    cam_fov = 34 if is_landscape else 42
    hud_scale_css = (
        f"\n        width: {base_w}px; height: {base_h}px; transform: scale({hud_scale:g}); transform-origin: top left;"
        if abs(hud_scale - 1.0) > 1e-6
        else ""
    )

    handle_json = json.dumps(CHANNEL_HANDLES.get(lang, "@cosmos-en"))
    safe_call = html.escape(hook_title.strip().upper()[:28] or "STORY")
    call_start = round(min(2.4, duration_s * 0.12), 3)
    call_dur = round(min(2.2, max(1.0, duration_s * 0.16)), 3)

    index_html = f"""<!doctype html>
<html lang="{html.escape(lang)}">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={w_px}, height={h_px}" />
    <script src="./assets/vendor/gsap.min.js"></script>
    <script>
      window.__sceneReady = false;
      window.__hfPendingSeek = null;
      window.addEventListener("hf-seek", (e) => {{
        if (!window.__sceneReady && e && e.detail) window.__hfPendingSeek = e.detail.time;
      }});
    </script>
    <script type="importmap">
      {{ "imports": {{ "three": "./assets/vendor/three/build/three.module.js", "three/addons/": "./assets/vendor/three/examples/jsm/" }} }}
    </script>
    <style>
      @font-face {{ font-family: "MontserratCap"; src: url("assets/fonts/Montserrat-ExtraBold.ttf") format("truetype"); font-weight: 800; }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body, #root {{ width: {w_px}px; height: {h_px}px; overflow: hidden; background: #5e93d9; font-family: "MontserratCap", sans-serif; }}
      #scene3d {{ position: absolute; inset: 0; width: {w_px}px; height: {h_px}px; display: block; z-index: 1; }}
      #hud-layer {{ position: absolute; inset: 0; z-index: 5; pointer-events: none;{hud_scale_css} }}
      .stylea-title {{
        position: absolute; top: {"56px" if is_landscape else "182px"}; left: 0; width: 100%; text-align: center;
      }}
      .stylea-title-txt {{
        display: inline-block; font-size: 48px; font-weight: 800; color: #facc15;
        paint-order: stroke fill; -webkit-text-stroke: 10px #0b0a0c;
        text-shadow: 0 5px 0 #0b0a0c, 0 10px 18px rgba(0,0,0,0.45);
      }}
      #captions-host {{ position: absolute; inset: 0; z-index: 10;{hud_scale_css} }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{round(duration_s, 3)}" data-fps="30" data-width="{w_px}" data-height="{h_px}">
      <canvas id="scene3d" width="{w_px}" height="{h_px}" data-layout-allow-overflow></canvas>
      <div id="hud-layer">
        <div id="hero-callout" class="clip stylea-title" data-start="{call_start}" data-duration="{call_dur}" data-track-index="1">
          <span id="hero-callout-inner" class="stylea-title-txt">{safe_call}</span>
        </div>
      </div>
      <div id="captions-host" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{round(duration_s, 3)}" data-track-index="3" data-track-kind="captions" data-width="{base_w}" data-height="{base_h}"></div>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#hero-callout-inner", {{ scale: 0.4, opacity: 0 }}, {{ scale: 1.0, opacity: 1, duration: 0.14, ease: "power2.out" }}, {call_start});
      tl.to("#hero-callout-inner", {{ scale: 0.72, opacity: 0, duration: 0.12, ease: "power2.in" }}, {round(call_start + call_dur - 0.12, 3)});
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
    <script type="module">
      import * as THREE from "three";
      import {{ RoundedBoxGeometry }} from "three/addons/geometries/RoundedBoxGeometry.js";
      import {{ EffectComposer }} from "three/addons/postprocessing/EffectComposer.js";
      import {{ RenderPass }} from "three/addons/postprocessing/RenderPass.js";
      import {{ UnrealBloomPass }} from "three/addons/postprocessing/UnrealBloomPass.js";
      import {{ OutputPass }} from "three/addons/postprocessing/OutputPass.js";

      const CHANNEL_HANDLE = {handle_json};
      const DUR = {round(duration_s, 3)};
      const canvas = document.getElementById("scene3d");
      const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, powerPreference: "high-performance" }});
      renderer.setPixelRatio(window.devicePixelRatio || 1);
      renderer.setSize({w_px}, {h_px}, false);
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.NeutralToneMapping;
      renderer.shadowMap.enabled = true;
      renderer.shadowMap.type = THREE.PCFShadowMap;

      const scene = new THREE.Scene();
      scene.background = new THREE.Color(0xb8d0ec);
      scene.fog = new THREE.FogExp2(0xb8d0ec, 0.012);
      const camera = new THREE.PerspectiveCamera({cam_fov}, {w_px} / {h_px}, 0.2, 160);
      const rt = new THREE.WebGLRenderTarget({w_px}, {h_px}, {{ type: THREE.HalfFloatType, samples: renderer.capabilities.isWebGL2 ? 4 : 0 }});
      const composer = new EffectComposer(renderer, rt);
      composer.addPass(new RenderPass(scene, camera));
      composer.addPass(new UnrealBloomPass(new THREE.Vector2({w_px}, {h_px}), 0.24, 0.4, 0.98));
      composer.addPass(new OutputPass());

{js_seeded_fn(indent=6)}
{js_ref_cel_helpers(indent=6)}

      const hemi = new THREE.HemisphereLight(0xfffbeb, 0x5a6050, 1.15);
      scene.add(hemi);
      const sun = new THREE.DirectionalLight(0xffe8c2, 1.75);
      sun.position.set(10, 18, 12);
      sun.castShadow = true;
      sun.shadow.mapSize.set(1024, 1024);
      scene.add(sun);

      // Suburban turf lawn + soil slice + sky clouds (video2/video4 Style A calibrated ground)
      const turf = makeStyledMesh(new THREE.CylinderGeometry(36, 36, 0.8, 48), celMat(0x4d944d), {{ ink: false }});
      turf.position.y = -0.42;
      scene.add(turf);

      const habitat = new THREE.Group();
      scene.add(habitat);
      const floor = makeStyledMesh(new RoundedBoxGeometry(5.6, 0.36, 4.4, 3, 0.06), celMat(0xffffff, {{ map: makeWoodPlankTex() }}));
      floor.position.y = 0.18;
      habitat.add(floor);
      const backW = makeStyledMesh(new RoundedBoxGeometry(5.6, 3.6, 0.32, 3, 0.06), celMat(0xffffff, {{ map: makePlasterWallTex("#d9cfbe", "#b79e7d", CHANNEL_HANDLE) }}));
      backW.position.set(0, 2.1, -2.0);
      habitat.add(backW);
      const leftW = makeStyledMesh(new RoundedBoxGeometry(0.32, 3.6, 4.4, 3, 0.06), celMat(0xffffff, {{ map: makePlasterWallTex() }}));
      leftW.position.set(-2.62, 2.1, 0);
      habitat.add(leftW);

      const desk = makeStyledMesh(new RoundedBoxGeometry(1.7, 0.9, 0.9, 3, 0.06), celMat(0x8a674b));
      desk.position.set(-1.3, 0.81, -1.35);
      habitat.add(desk);
      const lamp = makeStyledMesh(new THREE.ConeGeometry(0.28, 0.38, 14), celMat(0xfde047, {{ emissive: 0xfbbf24, emissiveIntensity: 0.4 }}));
      lamp.position.set(-1.6, 1.5, -1.35);
      habitat.add(lamp);

      const human = makeToonHuman(0x2563eb, 0x334155);
      human.root.position.set(0.35, 0.36, -0.3);
      habitat.add(human.root);

      const clouds = [];
      for (let i = 0; i < 12; i++) {{
        const c = makeStyledMesh(new THREE.SphereGeometry(1.4 + seeded(i) * 1.1, 14, 10), celMat(0xf8fafc), {{ inkThick: 0.02, cast: false }});
        c.scale.set(1.5, 0.65, 1.0);
        c.position.set((i - 6) * 4.5, 7.5 + seeded(i + 9) * 3.0, -14 - (i % 3) * 4);
        scene.add(c);
        clouds.push(c);
      }}

      function renderAt(t) {{
        const p = Math.max(0, Math.min(1, t / Math.max(1.0, DUR)));
        for (let i = 0; i < clouds.length; i++) clouds[i].position.x = ((i - 6) * 4.5 + t * 0.6 + 28) % 56 - 28;
        human.armL.rotation.z = -0.25 + Math.sin(t * 3.5) * 0.25;
        human.armR.rotation.z = 0.25 - Math.sin(t * 3.5) * 0.25;
        human.head.rotation.y = Math.sin(t * 2.2) * 0.24;

        // Continuous 3/4 camera glide + subtle whip-orbit around midpoint (zero static holds >=4f)
        const orb = Math.sin(p * Math.PI * 2) * 1.35;
        const zoom = 9.8 - p * 2.2;
        camera.position.set(6.8 + orb, 4.1 - p * 0.6, zoom);
        camera.lookAt(0.0, 1.9, -0.2);
        composer.render();
      }}
      window.addEventListener("hf-seek", (e) => renderAt(e.detail.time));
      renderAt(0);
      window.__sceneReady = true;
      if (window.__hfPendingSeek !== null) {{
        const pt = window.__hfPendingSeek; window.__hfPendingSeek = null; renderAt(pt);
      }}
    </script>
  </body>
</html>
"""

    ok, errs = validate_composition_against_ref_style(index_html, captions_html, style="A")
    if not ok:
        raise RuntimeError(f"Style A Reference Lock validation failed: {errs}")

    cap_path = comp_dir / "captions.html"
    idx_path = hf_dir / "index.html"
    cap_path.write_text(captions_html, encoding="utf-8")
    idx_path.write_text(index_html, encoding="utf-8")
    return idx_path, cap_path
