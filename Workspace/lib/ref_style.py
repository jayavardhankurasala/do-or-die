"""Canonical video1..5 Reference Style Engine & validator (locks all future generated videos)."""

from __future__ import annotations

import re
from typing import Any

# Measured constants from E:/doordie/References/style-notes.md (16,186 native frames)
STYLE_A_SPEC: dict[str, Any] = {
    "name": "Style A — 3D Cel-Shaded Cutaway (video1..video4)",
    "caption_bottom_pct": 31.5,
    "caption_hold_target_ms": (233.0, 267.0),
    "caption_stroke_px": 9,
    "camera_angle_deg": (35, 42),
    "whip_pan_frames": (7, 15),
    "max_hold_frames_pct": 35.0,
    "ink_hex": "#0b0a0c",
    "ink_share_min_pct": 1.5,
    "tone_mapping": "NeutralToneMapping",
    "shadow_map": "PCFShadowMap",
    "film_grain": False,
    "palettes": {
        "storm": {"grass": "#99a559", "steel": "#54565b", "sky": "#958a79", "soil": "#5a3623"},
        "suburban": {"grass": "#4d944d", "foliage": "#96c789", "wood": "#b77848", "sky_top": "#5e93d9", "sky_bot": "#b8d0ec"},
        "habitat": {"wall": "#c3b493", "wood": "#8a674b", "glass": "#58737c", "slate": "#6d7883"},
        "venus_surface": {"sky_top": "#9a3412", "sky_bot": "#ea580c", "rock": "#6b2610", "lava": "#fb923c", "wall": "#d6cbb8"},
        "venus_clouds": {"sky_top": "#d97706", "sky_bot": "#fde68a", "cloud": "#fef3c7", "cloud_shade": "#f59e0b"},
    },
}

STYLE_B_SPEC: dict[str, Any] = {
    "name": "Style B — 3D Dollhouse Dual-Tone Cutaway (video5)",
    "caption_bottom_pct": 40.3,
    "caption_hold_target_ms": (380.0, 480.0),
    "caption_all_caps": True,
    "warm_wall": "#884929",
    "cool_bunker": "#292436",
    "cool_bounce": "#5d6a95",
}


def js_ref_cel_helpers(indent: int = 6) -> str:
    """Return canonical video1..5 Three.js Style A helpers (2-tone cel, crisp EdgesGeometry creases, wood/plaster textures, ~5.5 HH human, sky gradient)."""
    p = " " * indent
    return f"""{p}const refGradData = new Uint8Array([104, 104, 104, 255, 198, 198, 198, 255, 255, 255, 255, 255]);
{p}const refToonGrad = new THREE.DataTexture(refGradData, 3, 1, THREE.RGBAFormat);
{p}refToonGrad.minFilter = THREE.NearestFilter;
{p}refToonGrad.magFilter = THREE.NearestFilter;
{p}refToonGrad.needsUpdate = true;

{p}function celMat(hex, opts = {{}}) {{
{p}  return new THREE.MeshToonMaterial({{ color: hex, gradientMap: refToonGrad, ...opts }});
{p}}}

{p}function addInkAndCreases(mesh, silhouetteThick = 0.032, edgeThresh = 26) {{
{p}  if (silhouetteThick > 0) {{
{p}    const ink = new THREE.Mesh(mesh.geometry, new THREE.MeshBasicMaterial({{ color: 0x0b0a0c, side: THREE.BackSide }}));
{p}    ink.scale.setScalar(1.0 + silhouetteThick);
{p}    mesh.add(ink);
{p}  }}
{p}  if (edgeThresh > 0) {{
{p}    const edges = new THREE.LineSegments(
{p}      new THREE.EdgesGeometry(mesh.geometry, edgeThresh),
{p}      new THREE.LineBasicMaterial({{ color: 0x0b0a0c }})
{p}    );
{p}    mesh.add(edges);
{p}  }}
{p}  return mesh;
{p}}}

{p}function makeStyledMesh(geo, mat, opts = {{}}) {{
{p}  const m = new THREE.Mesh(geo, mat);
{p}  m.castShadow = opts.cast !== false;
{p}  m.receiveShadow = opts.recv !== false;
{p}  if (opts.ink !== false) addInkAndCreases(m, opts.inkThick ?? 0.030, opts.edgeThresh ?? 26);
{p}  return m;
{p}}}

{p}function makePlasterWallTex(baseHex = "#d9cfbe", wainscotHex = "#b79e7d", stencilHandle = "") {{
{p}  const cv = document.createElement("canvas");
{p}  cv.width = 512; cv.height = 512;
{p}  const ctx = cv.getContext("2d");
{p}  ctx.fillStyle = baseHex;
{p}  ctx.fillRect(0, 0, 512, 512);
{p}  // Clean painted wainscoting lower panel & trim molding (video4 style)
{p}  ctx.fillStyle = wainscotHex;
{p}  ctx.fillRect(0, 330, 512, 182);
{p}  ctx.strokeStyle = "#5a4636";
{p}  ctx.lineWidth = 4;
{p}  ctx.beginPath(); ctx.moveTo(0, 330); ctx.lineTo(512, 330); ctx.stroke();
{p}  for (let x = 24; x < 512; x += 96) {{
{p}    ctx.strokeRect(x, 354, 72, 128);
{p}  }}
{p}  if (stencilHandle) {{
{p}    ctx.save();
{p}    ctx.globalAlpha = 0.15;
{p}    ctx.fillStyle = "#3b2f26";
{p}    ctx.font = "bold 20px monospace";
{p}    ctx.textAlign = "center";
{p}    ctx.fillText(stencilHandle, 256, 498);
{p}    ctx.restore();
{p}  }}
{p}  const tex = new THREE.CanvasTexture(cv);
{p}  tex.colorSpace = THREE.SRGBColorSpace;
{p}  return tex;
{p}}}

{p}function makeWoodPlankTex(baseHex = "#b78c64", seamHex = "#664938") {{
{p}  const cv = document.createElement("canvas");
{p}  cv.width = 512; cv.height = 512;
{p}  const ctx = cv.getContext("2d");
{p}  ctx.fillStyle = baseHex;
{p}  ctx.fillRect(0, 0, 512, 512);
{p}  ctx.strokeStyle = seamHex;
{p}  ctx.lineWidth = 4;
{p}  for (let y = 0; y < 512; y += 64) {{
{p}    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(512, y); ctx.stroke();
{p}    const off = (y / 64) % 2 === 0 ? 128 : 256;
{p}    ctx.beginPath(); ctx.moveTo(off, y); ctx.lineTo(off, y + 64); ctx.stroke();
{p}  }}
{p}  const tex = new THREE.CanvasTexture(cv);
{p}  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
{p}  tex.repeat.set(2, 2);
{p}  tex.colorSpace = THREE.SRGBColorSpace;
{p}  return tex;
{p}}}

{p}function makeToonHuman(shirtHex = 0x2563eb, pantsHex = 0x334155) {{
{p}  // ~5.5 head-heights articulated cartoon human matching video2/video4 proportions
{p}  const root = new THREE.Group();
{p}  const torso = makeStyledMesh(new RoundedBoxGeometry(0.56, 0.78, 0.34, 3, 0.10), celMat(shirtHex), {{ edgeThresh: 34 }});
{p}  torso.position.y = 0.88;
{p}  root.add(torso);

{p}  const headGrp = new THREE.Group();
{p}  headGrp.position.y = 1.54;
{p}  root.add(headGrp);
{p}  const head = makeStyledMesh(new THREE.SphereGeometry(0.27, 20, 16), celMat(0xf4b68c), {{ inkThick: 0.032, edgeThresh: 0 }});
{p}  head.scale.set(0.92, 1.05, 0.94);
{p}  headGrp.add(head);

{p}  const hair = makeStyledMesh(new THREE.SphereGeometry(0.285, 18, 14, 0, Math.PI * 2, 0, Math.PI * 0.58), celMat(0x2d1e17), {{ ink: false }});
{p}  hair.position.set(0, 0.03, -0.02);
{p}  headGrp.add(hair);

{p}  const ew = new THREE.MeshBasicMaterial({{ color: 0xe2e8f0 }});
{p}  const ep = new THREE.MeshBasicMaterial({{ color: 0x0b0a0c }});
{p}  const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.044, 8, 8), ew);
{p}  eyeL.position.set(-0.085, 0.02, 0.245);
{p}  const eyeR = eyeL.clone(); eyeR.position.x = 0.085;
{p}  const pupL = new THREE.Mesh(new THREE.SphereGeometry(0.024, 8, 8), ep);
{p}  pupL.position.set(-0.085, 0.02, 0.272);
{p}  const pupR = pupL.clone(); pupR.position.x = 0.085;
{p}  headGrp.add(eyeL, eyeR, pupL, pupR);

{p}  const armL = makeStyledMesh(new RoundedBoxGeometry(0.16, 0.64, 0.16, 2, 0.06), celMat(shirtHex), {{ edgeThresh: 36 }});
{p}  armL.position.set(-0.37, 0.96, 0.04);
{p}  const armR = makeStyledMesh(new RoundedBoxGeometry(0.16, 0.64, 0.16, 2, 0.06), celMat(shirtHex), {{ edgeThresh: 36 }});
{p}  armR.position.set(0.37, 0.96, 0.04);
{p}  root.add(armL, armR);

{p}  const legL = makeStyledMesh(new RoundedBoxGeometry(0.20, 0.56, 0.20, 2, 0.05), celMat(pantsHex), {{ edgeThresh: 36 }});
{p}  legL.position.set(-0.14, 0.30, 0.12);
{p}  const legR = legL.clone(); legR.position.x = 0.14;
{p}  root.add(legL, legR);

{p}  return {{ root, head: headGrp, torso, armL, armR, legL, legR }};
{p}}}"""


def validate_composition_against_ref_style(index_html: str, captions_html: str, style: str = "A") -> tuple[bool, list[str]]:
    """Enforce mandatory video1..5 reference invariants on any generated HyperFrames composition."""
    errors: list[str] = []
    if "RoundedBoxGeometry" not in index_html:
        errors.append("Missing RoundedBoxGeometry beveled geometry requirement (video1..5 Style Lock)")
    if "EffectComposer" not in index_html or "OutputPass" not in index_html:
        errors.append("Missing EffectComposer -> OutputPass post-processing chain")
    if "NeutralToneMapping" not in index_html:
        errors.append("Missing THREE.NeutralToneMapping requirement")
    if "PCFShadowMap" not in index_html:
        errors.append("Missing THREE.PCFShadowMap requirement")
    if not any(h in index_html for h in ("@cosmos-en", "@gamma-hin", "@cosmos-tel")):
        errors.append("Missing diegetic 3D object watermark stencil (@cosmos-en/@gamma-hin/@cosmos-tel)")
    if "filmGrain" in index_html.lower() and "grain = true" in index_html.lower():
        errors.append("Film grain must stay OFF per video1..5 reference spec")
    expected_band = "40.3%" if style.upper() == "B" else "31.5%"
    if expected_band not in captions_html and "14%" not in captions_html:
        errors.append(f"Captions missing Style {style} vertical safe band ({expected_band} / 14% 16:9)")
    if "9px #0b0a0c" not in captions_html and "9 px #0b0a0c" not in captions_html:
        errors.append("Captions missing 9px #0b0a0c Style A stroke")
    if not re.search(r"window\.addEventListener\(['\"]hf-seek['\"]", index_html):
        errors.append("Missing HyperFrames hf-seek listener")
    return (len(errors) == 0, errors)
