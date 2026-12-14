# E:\doordie — Autonomous Trilingual YouTube Shorts Studio

Automated, 100%-free, zero-paid-API **"Script-in → Retention-Engineered Trilingual MP4-out"** cinema studio targeting 9.5–9.8/10 craft across **English (`en`), Hindi (`hi`), and Telugu (`te`)**.

---

## 1. Workspace Layout
- `E:\doordie\AGENTS.md` — Studio contract read by local Antigravity & cloud Remote Agents.
- `E:\doordie\Inputs\` — Optional user `.txt` / `.md` source scripts.
- `E:\doordie\References\` — `video1..5.mp4`, calibrated `style-notes.md`, and `all_frames_telemetry.json`.
- `E:\doordie\Workspace\` — Build scripts, `fonts/`, `colab_t4_gpu_worker.ipynb`, `daily_automation_prompt.md`, `trilingual_test/`, and `<slug>/` working builds.
- `E:\doordie\Exports\` — Final muxed MP4 deliverables (`<slug>_en.mp4`, `<slug>_hi.mp4`, `<slug>_te.mp4`).
- `E:\doordie\remotion-tmp\` — Scratch render/Chrome temp dir (ALWAYS clean after export; never write scratch bundles to `C:\`).

---

## 2. Installed Studio Skills (`E:\doordie\.agents\skills\`)
1. `studio-pipeline` — Master v2.0 trilingual orchestrator (`/swarm`, Tier 1/2 video, 4-bus audio).
2. `cartoon-3d-short` — Three.js + Remotion cel-shaded cutaway engine & calibrated `STYLE_BIBLE.md` / `motion.md`.
3. `hyperframes` — HTML/CSS/GSAP frame-locked motion graphics, 3D hooks (`hf-seek`), and kinetic captions.
4. `hyperframes-cli` — Headless `check`, `snapshot`, `preview`, and `render` CLI loop.
5. `hyperframes-registry` — Ready-made HyperFrames transitions, overlays, titles, charts, and badges.
6. `media-use` — Local media generation, cutouts, color grades, and audio placement helpers.
7. `earshot` — Pure-CPU `earshot` bank SFX (`252` sounds), `make` foley/ambience stems, and sound auditing.
8. `real-sound` — Deterministic sound design, cue alignment (`peak_s`), ducking, and BS.1770 mastering.
9. `rea-video` — Shot-by-shot reverse-engineering for new reference videos.
10. `reverse-any-video` — Rebuild a reference video as an editable HyperFrames project.
11. `style-sampling` — Author new episodes matching a proven reference visual style.
12. `social-publisher` — Official trilingual YouTube Shorts (3 channels) & Instagram Reels (3 accounts) publisher (`Workspace/publish_social.py`).

---

## 3. Calibrated Style Rules (Style A & Style B)
- **Style A (Primary — 3D Cel-Shaded Cutaway, `References/video1..4` Lock):**
  - **Mandatory Reference-Only Rule:** ALL generated videos (manual episodes, `/studio-pipeline`, `/automation`, and Dark Green-Space Studio UI drops via `Workspace/lib/jobs.py` -> `lib/scene_templates.py`) MUST inherit `Workspace/lib/ref_style.py` and pass `validate_composition_against_ref_style()`. Never emit flat slates or generic boxes.
  - Dynamic `35–42°` 3/4 perspective camera choreography (never flat orthographic side-on); continuous glides (`0.15–0.35 %/f`), `7–15 f` blur-free whip-pans, zero static holds `>= 4 f` (`hold_frames_pct <= 35%`).
  - Mandatory `RoundedBoxGeometry` / beveled edges, crisp `#0b0a0c` `EdgesGeometry` architectural crease lines + back-face outlines (`>= 1.5%` ink share), painted wood/plaster `CanvasTexture` surfaces, articulated `~5.5` head-height cartoon humans, and floating bold black-stroked callout typography (zero boxy web cards).
  - `EffectComposer` post chain (`ink -> PCFShadowMap + contact shadows -> subtle warm bloom -> NEUTRAL tone map -> grade`, grain OFF). Default `720x1280` canvas (`--scale 1.0`, opt-in `--scale 1.5` native) -> `1080x1920` `30 fps` export.
  - True sliced 3D front-wall cutaways with thick cross-section rims and `#FFB347` warm interior lighting vs. exterior environment; slam bounce/squash physics + `8 f` shake + seam bursts + prop continuity.
  - Captions via `build_caption_groups(..., cadence_mode="reference_tight")` at **`31.5%` from bottom** (`9 px` `#0b0a0c` stroke + shadow), `1–2` lowercase words, `233–267 ms` median holds, `1–2 f` bounce settle; visual reveals lead SFX by `0–2 f`.
  - **Subtle Diegetic Watermark (3D Object Stencil):** Never use a floating 2D corner/screen overlay. Stamp the matching channel handle (`en`: `@cosmos-en`, `hi`: `@gamma-hin`, `te`: `@cosmos-tel`) directly onto the procedural `CanvasTexture` of ONE hero 3D object (container rib, hull plate, or supply crate/desk prop) using a small crisp monospace/industrial stencil matched to the surface tone at **12%–18% opacity**, placed safely inside the central 3/4 view.
- **Style B (Secondary — 3D Dollhouse Dual-Tone Cutaway):**
  - Minimal ink (`~1.5%`), warm tungsten/wood vs. cool indigo-violet lighting, `11–60 f` vertical elevator cranes, **ALL-CAPS** captions at **`40.3%` from bottom** (`433 ms` median holds).

---

## 4. Trilingual Broadcast Fonts & Voices
- **Local Font Bundle (`E:\doordie\Workspace\fonts\`):**
  - English (`en`): `Montserrat-ExtraBold.ttf`
  - Hindi (`hi`, Devanagari): `NotoSansDevanagari-ExtraBold.ttf`
  - Telugu (`te`): `NotoSansTelugu-ExtraBold.ttf`
  - *(Windows `NirmalaB.ttf` as last-resort fallback; always verify rendered PNGs for zero tofu boxes and clean conjuncts/matras/guninthalu.)*
- **TTS Voices (`edge-tts` / VoiceStudio CPU-safe):**
  - `en`: `en-US-AndrewMultilingualNeural` (or `en-IN-PrabhatNeural`)
  - `hi`: `hi-IN-MadhurNeural` (male) / `hi-IN-SwaraNeural` (female)
  - `te`: `te-IN-MohanNeural` (male) / `te-IN-ShrutiNeural` (female)
  - Always normalize spoken numbers/units per language (e.g., `"165 miles per hour"`), capture `WordBoundary` ms timestamps (with automatic `SentenceBoundary`/proportional fallback), and transcreate rather than literally translate.

---

## 5. Audio Spec & Hardware Constraints (8 GB RAM Windows)
- **4-Bus Mix:** Bus 1 Broadcast VO (`highpass=f=80`, `+2dB@160Hz`, `+3dB@3.5kHz`, `+1.5dB@10kHz`, `volume=6dB`, `acompressor` 3:1, limiter) + Bus 2 interior-muffled (`~900 Hz`) stereo ambience + Bus 3 dense `earshot` foley (`1.3–1.5 hits/s` legacy, opt-in `--density-mode motivated` `>= 1.2/s`) + Bus 4 tension pulse with `0.35 s stop_down` silence before twists. Pre-AAC WAV master `-1.3` to `-1.6 dBTP` (`-1.6/-2.0/-2.4` retry ladder); final MP4 **`-14.2 LUFS` / `<= -1.0 dBTP`**.
- **8 GB RAM Render Lock:** Never install local Blender (offload heavy 3D to `Workspace/colab_t4_gpu_worker.ipynb`). Run only **ONE** heavy Chrome/HyperFrames/FFmpeg/VoiceStudio inference task at a time, set `TEMP`/`TMP`/`REMOTION_TMP=E:/doordie/remotion-tmp`, set `EARSHOT_THREADS=3`, keep film grain OFF, and clean `remotion-tmp` after export.
- **Cloud / Mobile Sync:** No local Google Drive for Desktop mount was detected on this PC; `gdrive` CLI plugin is connected (`DoOrDie_Exports`) alongside `Workspace/phone_portal.py` (`:8787`).

---

## 6. Smart Tool Router (Best-Tool-Per-Stage)
- **Reference RE:** `rea-video` (shot breakdown) -> calibrated `References/style-notes.md`
- **3D Visuals:** Tier 1 Three.js Ultra (`RoundedBoxGeometry` + `EffectComposer`) | Tier 2 `Workspace/colab_t4_gpu_worker.ipynb` (Colab T4 Blender)
- **Captions, PiP & HUD:** `hyperframes` + `hyperframes-registry` + `Workspace/fonts/` ExtraBold TTFs
- **Voiceover:** `edge-tts` (`AndrewMultilingual` / `Madhur` / `Mohan`) | VoiceStudio CPU-safe (+ immediate RAM flush)
- **Word Timestamps:** `edge-tts` `WordBoundary` | `faster-whisper` (`tiny`, CPU `int8`, `HF_HOME=E:\doordie\Workspace\whisper-cache`) / proportional fallback
- **SFX & Foley:** `earshot` (`EARSHOT_THREADS=3`, `1.3–1.5 hits/s`, peak-aligned `0–2 f` behind visuals)
- **4-Bus Master & Mux:** `Workspace/ffmpeg_master.py` (`lib/audio_utils.py`, Bus 1 VO EQ/comp, `~900 Hz` interior muffle, `0.35 s stop_down`, `-1.3` to `-1.6 dBTP` pre-AAC -> `-14.2 LUFS` / `<= -1.0 dBTP` MP4, CRF `16–17` `faststart`)
- **Mobile Delivery:** `gdrive` (`DoOrDie_Exports` -> `Workspace/automation_log.md`) + `Workspace/phone_portal.py` (`http://<LAN-IP>:8787`, PIN in `.portal_pin`)
- **Social Publishing (Stage 8, Optional):** `/social-publisher` (`Workspace/publish_social.py` -> 3 YT channels + 3 IG Reels accounts, `--dry-run` preflight)

