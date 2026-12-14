---
name: studio-pipeline
version: "2.0"
description: Master v2.0 orchestrator for the 100%-free, zero-paid-API Trilingual (English, Hindi, Telugu) YouTube Shorts cinema pipeline in E:\doordie ("Script-in -> Retention-Engineered Trilingual MP4-out", 9.5-9.8/10 visual & audio craft). Coordinates cartoon-3d-short, hyperframes, hyperframes-registry, media-use, earshot, real-sound, and rea-video under 8 GB RAM Windows hardware discipline using full-FPS calibrated numbers from STYLE_BIBLE.md, motion.md, and References/style-notes.md.
---

# Studio Pipeline v2.0 (`/studio-pipeline`)

End-to-end trilingual (`en`, `hi`, `te`) production pipeline inside `E:\doordie` delivering broadcast-grade `9:16` animated Shorts into `E:\doordie\Exports\<slug>_<lang>.mp4`, calibrated across `16,186` native reference frames (`References/style-notes.md`, `.agents/skills/cartoon-3d-short/references/STYLE_BIBLE.md`, `references/reports/motion.md`).

---

## 0. Hard Hardware Rules (8 GB RAM Windows PC)
1. **Strict Sequential Stages (Never Overlap Heavy Engines):** NEVER run VoiceStudio/TTS inference and Chrome/HyperFrames rendering at the same time. Always flush VoiceStudio memory before launching any render.
2. **Keep `C:\` Clean & Never Install Local Blender:** Always set `TEMP`, `TMP`, and `REMOTION_TMP` to `E:/doordie/remotion-tmp` (use forward slashes in JS configs). Use Tier 2 (`E:\doordie\Workspace\colab_t4_gpu_worker.ipynb`) whenever heavy Blender EEVEE/Cycles rendering is desired.
3. **Zero Paid APIs & Commercial-Safe Audio Only:** Never call paid cloud TTS/video/SFX APIs. When using VoiceStudio, select only commercial-safe CPU engines (e.g., `audio.cpp` `dots.tts` SOAR / KittenTTS / PocketTTS—never CC-BY-NC default weights).
4. **CPU-Only `earshot`:** Run `earshot` with `EARSHOT_THREADS=3`; keep optional `[listen]` models off unless requested.
5. **Draft-First Rendering & Film Grain OFF:** Validate keyframes with `hyperframes snapshot` and draft renders before final encoding (`H.264 CRF 16–18`). Keep film grain OFF.

---

## 1. Video Engine — Two Tiers (No Local Blender Needed)

### Tier 1 — Local Three.js Ultra (`~9.0–9.5/10`)
1. **Geometry & Framing (`RoundedBoxGeometry` Mandatory):**
   - Use beveled edges (`RoundedBoxGeometry` / extruded bevels — no sharp raw boxes) on containers, props, crates, vehicles, and furniture.
   - Dynamic **`35–42°` 3/4 perspective camera choreography** (never flat orthographic side-on): orbit continuously across beats, crane down underground for foundation/pier cutaways, push in toward sliced interiors on supply reveals, and pull back high for finale twists (`0.15–0.35 %/f` push-in, `7–15 f` blur-free whip-pans, zero static holds `>= 4 f`).
2. **`EffectComposer` Post-Processing Chain:**
   - Ordered stack: `ink/outline pass -> grounded PCFShadowMap + contact shadows -> subtle warm bloom (thr 1.0) on interior practicals/lightning -> NEUTRAL tone mapping -> calibrated Style A / Style B color grade` (MSAA 4, grain OFF). Default `720x1280` Three.js/HyperFrames canvas (`--scale 1.0`, or opt-in `--scale 1.5` native) upscaled to `1080x1920` `30 fps` final MP4.
3. **Shaders, Atmospheric World & Cutaways:**
   - **Custom GLSL Cel/Toon Ramp Shader:** Clean multi-band diffuse step ramp + subtle sky rim Fresnel lighting.
   - **Animated Wavy Water Shader:** Scrolling procedural foam lines and shoreline soft foam edge (keeping sealed container interiors bone-dry with perimeter water geometry or stencil/depth cut).
   - **True 3D Sliced Cutaways (No Ghost-Alpha Box):** Slide/slice exterior wall slabs cleanly to reveal a visible thick steel/concrete cross-section rim, inner structural ribs, and `#FFB347` warm practical interior lighting contrasting against cold `#6C8496` exterior storm light.
   - **Atmospheric World & Prop Continuity:** Volumetric multi-puff storm clouds, brief horizon lightning flashes, distant low-contrast skyline/crane silhouettes, swaying pines, rain/debris particles, articulated cel-shaded character with expressive eyebrows/eyes/reactions, bounce/squash-stretch physics, 8-frame impact shake, seam dust bursts, and damaged/crushed prop continuity after slams.

### Tier 2 — Free Colab T4 16 GB GPU Cloud Worker (`~9.8/10`)
- Use `E:\doordie\Workspace\colab_t4_gpu_worker.ipynb` for headless Linux Blender (`EEVEE` / `Cycles` + `Freestyle` crisp ink) and optional GPU TTS on Google's free T4 GPU with zero Windows GPU/driver issues.
- Download the clean 3D pass from Colab to `E:\doordie\Workspace\<slug>\render_3d\`, then composite language-specific captions (`en`, `hi`, `te`) and the 4-bus cinema mix locally in `E:\doordie`.

---

## 2. Audio Engine — 9.5–9.8/10 4-Bus Broadcast Cinema Mix

Build 4 dedicated stereo buses at `48 kHz / 24-bit` synced via `words_<lang>.json` (`t_cue - peak_s` sample alignment):

1. **Bus 1 — Broadcast VO:**
   - Normalize spoken numbers/units/abbreviations per language before TTS (e.g., `"165 miles per hour"`, `"165 मील प्रति घंटा"`, `"గంటకు 165 మైళ్ల"`).
   - Process via FFmpeg broadcast vocal chain:
     `highpass=f=80,equalizer=f=160:t=q:w=1.2:g=2,equalizer=f=3500:t=q:w=1.2:g=3,equalizer=f=10000:t=q:w=1.2:g=1.5,volume=6dB,acompressor=threshold=-18dB:ratio=3:attack=5:release=60,alimiter=limit=0.89`
2. **Bus 2 — Acoustic Ambience (Dynamic Interior Muffle):**
   - Layered stereo wind/rain/room beds (`earshot make`), automatically filtered through a **`~900 Hz` low-pass muffle** during sealed/interior cutaway shots and opening bright outdoors, ducked gently under active narration.
3. **Bus 3 — Dense `earshot` Foley (`1.3–1.5` hits/sec):**
   - Physical foley (`steel creaks, clanks, thuds, water slosh, latch locks, UI badge ticks, 55 Hz sub-bass + heavy slam booms`), placed so visual reveals lead SFX peaks by **`0–2 frames` (`0–50 ms`)**.
4. **Bus 4 — Escalating Tension Pulse + Silence Drop:**
   - Subtle rising tension pulse across escalation beats with a crisp **`0.35 s` `stop_down` silence pocket** right before the twist punchline.
- **Final Master Gate:** Two-pass BS.1770 / EBU R128 WAV master targets `-14.2 LUFS` and `-1.3` to `-1.6 dBTP` pre-AAC (using `-1.6, -2.0, -2.4` retry ladder in `build_audio.py`) so the final AAC MP4 stays **`-14.2 LUFS` / `<= -1.0 dBTP`** (`ffmpeg_master.py verify --assert`).

---

## 3. Trilingual Pipeline (`en`, `hi`, `te`)

### A. Broadcast Font Bundle (`E:\doordie\Workspace\fonts\`)
Always load local `@font-face` TTF files directly so HarfBuzz shapes English, Devanagari matras/conjuncts, and Telugu guninthalu/ottulu without tofu boxes:
- **English (`en`) / Hinglish / Tenglish:** `Montserrat-ExtraBold.ttf` (fallback `NotoSans-ExtraBold.ttf`)
- **Hindi (`hi`):** `NotoSansDevanagari-ExtraBold.ttf` (fallback `NirmalaB.ttf`)
- **Telugu (`te`):** `NotoSansTelugu-ExtraBold.ttf` (fallback `NirmalaB.ttf`)

### B. Transcreation (Never Literal Translation)
Adapt every hook, escalation turn (*"If you X -> But problem -> So you upgrade -> That's named thing"*), and callback twist into natural, punchy conversational speech. Each language builds and renders **sequentially** on its own voice timeline (`en` `48.408 s`, `hi` `64.464 s`, `te` `58.368 s` for `mariana_bedroom`, taking `4m 55.9s + 6m 25.8s + 5m 58.0s` render time):
- **English (`en`):** Punchy YouTube Shorts narration (`"If you hide inside..."`).
- **Hindi (`hi`):** Natural conversational Hindi (`"अगर आप कैटेगरी 5 तूफ़ान में..."`) or optional Hinglish mode (`"Agar aap Category 5 toofan mein..."`).
- **Telugu (`te`):** Snappy spoken Telugu (`"మీరు కేటగిరీ 5 తుఫానులో..."`) or optional Tenglish mode (`"Meeru Category 5 cyclone lo..."`).

### C. Voice Selection & Word-Timing Engine
- **English:** `en-US-AndrewMultilingualNeural` (primary) or `en-IN-PrabhatNeural`
- **Hindi:** `hi-IN-MadhurNeural` (male) / `hi-IN-SwaraNeural` (female)
- **Telugu:** `te-IN-MohanNeural` (male) / `te-IN-ShrutiNeural` (female)
- **Timing Rule:** Capture native `WordBoundary` millisecond offsets from `edge-tts`; if a voice yields `SentenceBoundary` only (zero `WordBoundary` chunks), automatically split sentence intervals proportionally across words (weighted by character/grapheme length) into `words_<lang>.json` so `1–2` word kinetic captions (`31.5%` bottom for Style A) remain locked to every beat.

### D. Language Feature Gate (`Workspace/lib/config.py`) & Outputs (`E:\doordie\Exports\`)
- **Active Default (`ENABLED_LANGS = ["en"]`):** English (`en`) is active by default; Hindi (`hi`) and Telugu (`te`) remain fully intact and tested behind the feature gate (re-enable via `ENABLED_LANGS = ["en", "hi", "te"]` or `--all-langs` / `--langs en,hi,te` after audio pacing approval).
- Render each enabled language composition sequentially under the 8 GB RAM mutex (`build_hf.py --lang <lang>` -> `hyperframes render` -> `ffmpeg_master.py mux`), exporting:
- `E:\doordie\Exports\<slug>_en.mp4`
- `E:\doordie\Exports\<slug>_hi.mp4`
- `E:\doordie\Exports\<slug>_te.mp4`

---

## 4. Calibrated Style Presets Reference (`video1..5` Only Lock)
- **Strict Enforcement:** ALL generated videos (episodes, `/automation`, and Dark Green-Space Studio UI jobs via `Workspace/lib/jobs.py` + `lib/scene_templates.py`) MUST use `Workspace/lib/ref_style.py` (`celMat`, `makeStyledMesh` with `EdgesGeometry` crease lines + `#0b0a0c` back-face outlines, `makePlasterWallTex`, `makeWoodPlankTex`, `makeToonHuman`, continuous camera glides keeping `hold_frames_pct <= 35%`) and pass `validate_composition_against_ref_style()`. Never render flat slates or generic un-outlined cubes.
- **Style A (3D Cel-Shaded Cutaway, Primary `video1..4`):** Lower-middle `31.5%` bottom captions (`build_caption_groups(..., cadence_mode="reference_tight")`), lowercase bold white sans/Indic ExtraBold with `9 px #0b0a0c` stroke + drop shadow, `233–267 ms` holds, `1–2 f` bounce settle, `7–15 f` whip-pans, `>>`/`<<` montage badges, floating yellow/cyan black-stroked display callouts (no bulky dark boxes), golden-amber highlight wash, true sliced cutaway reveal.
- **Style B (3D Dollhouse Dual-Tone Cutaway, Secondary `video5`):** `40.3%` bottom ALL-CAPS captions, `433 ms` median holds, `11–60 f` vertical elevator cranes, warm tungsten vs cool indigo-blue contrast.

---

## 5. `/swarm` Team Mode (4-Worker Parallel + Render Mutex)

When the user invokes `/swarm`, the Coordinator runs `title`/`add`/`status` on the shared board and assigns these 4 specialized workers:

1. **`@script-i18n` (Script, Transcreation & Speech Timing):**
   - Inspects `E:\doordie\Inputs\` or authors a viral Style A/B retention script (`script.md`), transcreates it idiomatically into English (`en`), Hindi (`hi`), and Telugu (`te`), normalizes numbers/abbreviations for speech, and generates `edge-tts` (or CPU-safe VoiceStudio + flush) audio + `words_<lang>.json` (`WordBoundary` ms timestamps with automatic proportional fallback).
2. **`@scene-3d` (3D Visuals & Colab T4 Payload):**
   - Authors the language-neutral Tier 1 Three.js Ultra scene (`RoundedBoxGeometry` / beveled edges, `EffectComposer` post-processing, custom GLSL cel-ramp + animated foam water shader, volumetric storm clouds + horizon lightning, true 3D sliced wall cutaway with warm `#FFB347` interior vs `#6C8496` exterior, articulated cel-shaded character with expressions, slam physics & prop continuity) OR prepares the `E:\doordie\Workspace\colab_t4_gpu_worker.ipynb` payload for Tier 2 headless Blender.
3. **`@audio-mix` (4-Bus Broadcast Cinema Mix & Mastering):**
   - Generates dense `earshot` SFX & foley (`EARSHOT_THREADS=3`, `1.3–1.5 hits/s`), builds the 4-bus stereo timeline (`Bus 1` VO EQ/comp/limiter, `Bus 2` exterior/interior `~900 Hz` muffled ambience, `Bus 3` peak-aligned foley `0–2 f` after visual reveals, `Bus 4` tension pulse + `0.35 s stop_down` silence before the twist), and locks the final master to **`-14.2 LUFS` / `-1.0 dBTP`**.
4. **`@verifier` (Visual QA, Script Shaping & Stream Gate):**
   - Runs `npx hyperframes check --json --safe-zone shorts`, captures and visually inspects **6 keyframe snapshots** plus all **3 language caption renders** (`en`, `hi`, `te`) for broken geometry, missing Devanagari/Telugu matras/guninthalu or tofu boxes, safe-zone overlaps, prop continuity, and final MP4 `ffprobe`/`ebur128` compliance. Rejects broken frames or out-of-spec audio before final export.

### Strict 8 GB RAM Render Lock
- **Parallel Safe Phase:** `@script-i18n` (transcreation + lightweight `edge-tts`), `@scene-3d` (code authoring), and `@audio-mix` (`earshot` SFX synthesis / audio stem mixing) may run concurrently in isolated scripts/folders.
- **Exclusive Render Mutex:** The Coordinator MUST serialize heavy processes—**only ONE Chromium (`HyperFrames` / `chrome-headless-shell`), VoiceStudio inference, or FFmpeg H.264 encode may run at any instant**. Always set `TEMP`, `TMP`, and `REMOTION_TMP` to `E:/doordie/remotion-tmp`, keep film grain OFF, and purge `remotion-tmp` immediately after muxing.

---

## 6. Browser Control & Automated Visual QA

- **Topic Research & Cloud UI (`browseros-neo` MCP, `http://127.0.0.1:9010/mcp`):**
  - Used by `@research` / `@script-i18n` / `@verifier` for live web research (curiosity topics, scientific facts, Google Colab T4 execution, YouTube Shorts trend checks, or Freesound/Mixkit sourcing).
  - Follow `browseros-neo` etiquette: name the session (`name_session`), isolate tasks into `<= 5` tabs, compose multi-step checks inside a single `run` call, and never bypass logins/CAPTCHAs. If `http://127.0.0.1:9010/mcp` is unreachable (`browser session not connected`), ask the user to start BrowserOS neo instead of faking browser actions.
- **Offline Deterministic Visual QA (`chrome-headless-shell` + HyperFrames CLI):**
  - Used locally by `@verifier` (`npx hyperframes snapshot`, `npx hyperframes check --json --safe-zone shorts`, and headless Chromium `--screenshot` over bundled `@font-face` TTFs in `E:\doordie\Workspace\fonts\`) to inspect keyframes and trilingual `1080x1920` captions cleanly with Chrome profiles quarantined inside `E:\doordie\remotion-tmp\`.

---

## 7. Mobile Delivery (`DoOrDie_Exports` via `gdrive` + Companion Portal)

- **Google Drive Auto-Upload (`gdrive` CLI):**
  - At the end of every `/studio-pipeline`, `/swarm`, or `/automation` run, upload every newly finished `E:\doordie\Exports\*.mp4` into the Google Drive folder `DoOrDie_Exports`:
    1. Search for the folder: `gdrive readonly search --name-contains "DoOrDie_Exports"`. If absent, create it once with `gdrive mutate mkdir "DoOrDie_Exports"`.
    2. Upload each deliverable: `gdrive mutate upload "E:\doordie\Exports\<slug>_<lang>.mp4" --parent <FOLDER_ID>`.
    3. Fetch each Drive view URL (`gdrive readonly url <FILE_ID>`) and log the file names, LUFS/true peak metrics, and Drive links into `E:\doordie\Workspace\automation_log.md`.
- **Local Mobile Companion Portal (`E:\doordie\Workspace\phone_portal.py`):**
  - Run `E:\doordie\Workspace\start_phone_portal.bat` on demand to monitor `automation_log.md`, inspect `Inputs/` & `Exports/`, stream/download MP4s over Wi-Fi (`http://<LAN-IP>:8787`), or drop new scripts directly into `E:\doordie\Inputs\` behind the 4-digit PIN stored in `E:\doordie\Workspace\.portal_pin`.

---

## 8. Smart Tool Router (Best-Tool-Per-Stage)

Route every stage through the single fastest, highest-craft local/cloud tool:

| Stage | Primary Tool | Fallback / Alternate | Notes |
| --- | --- | --- | --- |
| **Reference Reverse-Engineering** | `rea-video` | FFmpeg telemetry (`analyze_all_frames.py`) | Shot-by-shot breakdown before authoring new styles |
| **3D Scene Engine** | Tier 1 **Three.js Ultra** (`RoundedBoxGeometry` + `EffectComposer`) | Tier 2 **Colab T4 Blender** (`Workspace/colab_t4_gpu_worker.ipynb`) | Never install local Blender on 8 GB Windows |
| **2D Captions, PiP & Motion UI** | **HyperFrames** (`hyperframes`, `hyperframes-registry`, `hyperframes-cli`) | Direct `chrome-headless-shell` snapshots | `31.5%` bottom ExtraBold Indic/Latin fonts |
| **Trilingual Voiceover** | `edge-tts` (`en-US-AndrewMultilingualNeural`, `hi-IN-MadhurNeural`, `te-IN-MohanNeural`) | CPU-safe **VoiceStudio** (`http://127.0.0.1:3900/mcp/`) + flush RAM | Normalize spoken numbers/units per language |
| **Word Timing & QA Alignment** | Native `WordBoundary` (`edge-tts`) | **`faster-whisper`** (`tiny`, CPU `int8`, `HF_HOME=E:\doordie\Workspace\whisper-cache`) / `SentenceBoundary` proportional split | Required whenever external/custom audio lacks word JSON |
| **SFX & Foley Synthesis** | **`earshot`** (`EARSHOT_THREADS=3`) | `real-sound` deterministic placer | `1.3–1.5 hits/s`, peak-aligned `0–2 f` after reveal |
| **4-Bus Mix, Mastering & Mux** | **`Workspace/ffmpeg_master.py`** | Direct `ffmpeg` CLI (`loudnorm` + `ebur128`) | Bus 1 VO EQ/comp, `~900 Hz` interior muffle, `0.35 s stop_down`, `-14.2 LUFS` / `-1.0 dBTP`, CRF `16–17` `faststart` |
| **Mobile Delivery & Monitoring** | **`gdrive` (`DoOrDie_Exports`)** + **`Workspace/phone_portal.py`** | Local `Exports/*.mp4` copy | Auto-logs Drive links to `automation_log.md`; PIN-gated Wi-Fi preview |
| **Social Publishing (Optional)** | **`/social-publisher`** (`Workspace/publish_social.py`) | Manual upload from `DoOrDie_Exports` | Official YouTube Data v3 + Meta Graph Reels API (`--dry-run` first) |

---

## 9. Optional Stage 8 — Trilingual Social Publishing (`/social-publisher`)

When ready to publish exported trilingual Shorts (`Exports\<slug>_{en,hi,te}.mp4`):
1. Author localized `Workspace\<slug>\metadata_{en,hi,te}.json` (`title <= 100 chars` with `#Shorts`, native descriptions, tags, and Instagram captions).
2. Validate all 6 language/platform slots with `python E:\doordie\Workspace\publish_social.py --publish <slug> --langs en,hi,te --platforms youtube,instagram --dry-run`.
3. Only upload live when explicitly requested by the user and after credentials in `Workspace\secrets\social_config.json` are configured.

---

## Subtle Diegetic Watermark (3D Object Stencil)

- **Never** use a floating 2D corner/screen overlay watermark.
- Automatically stamp the matching channel handle onto the procedural `CanvasTexture` of **ONE hero 3D object** in the scene (e.g., stenciled onto a shipping container rib, engraved on a Bathysphere titanium hull plate, or printed on a supply crate/desk prop):
  - `en`: `@cosmos-en`
  - `hi`: `@gamma-hin`
  - `te`: `@cosmos-tel`
- **Style:** Small, crisp monospace/industrial stencil font, matched to the object's surface tone at **12%–18% opacity** (subtle engraved/painted look—invisible at a glance, clearly readable when inspected closely, and placed safely inside the central 3/4 view so it cannot be cropped out).




