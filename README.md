<div align="center">

<img src="Workspace/assets/hero_banner.svg" alt="DoOrDie Studio v2.0 Banner" width="100%"/>

<br/>

[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)
[![Cost](https://img.shields.io/badge/Cost-100%25%20Free%20%7C%20Zero%20Paid%20APIs-34d399?style=for-the-badge)]()
[![Languages](https://img.shields.io/badge/Languages-EN%20%C2%B7%20HI%20%C2%B7%20TE-38bdf8?style=for-the-badge)]()
[![Loudness](https://img.shields.io/badge/Master--14.2%20LUFS%20%7C%20--1.0%20dBTP-fbbf24?style=for-the-badge)]()
[![RAM](https://img.shields.io/badge/Hardware-8%20GB%20RAM%20Sequential%20Lock-f472b6?style=for-the-badge)]()

**Automated "Script-in -> Retention-Engineered Trilingual MP4-out" 3D Shorts cinema studio calibrated across `16,186` native reference frames.**

[Architecture](#-architecture--smart-tool-router) · [Trilingual Showcase](#-trilingual-broadcast-caption-showcase) · [Audio Engine](#-4-bus-broadcast-cinema-mix) · [Swarm & Automation](#-swarm-team-mode--mobile-delivery) · [Quick Start](#-quick-start)

</div>

---

## 🎯 Architecture & Smart Tool Router

```mermaid
flowchart LR
    IN["Inputs/ Script or Topic"] --> S["@script-i18n<br/>Transcreation + edge-tts<br/>WordBoundary / faster-whisper"]
    S --> V3D["@scene-3d<br/>Tier 1: Three.js Ultra (RoundedBox + EffectComposer)<br/>Tier 2: Colab T4 Blender"]
    S --> AUD["@audio-mix<br/>earshot Foley + 4-Bus Mix<br/>ffmpeg_master.py (-14.2 LUFS)"]
    V3D --> QA["@verifier<br/>HyperFrames Check + 6 Snapshots<br/>EN/HI/TE Glyph Verification"]
    AUD --> QA
    QA --> LOCK{"8 GB RAM<br/>Render Mutex"}
    LOCK --> MP4["Exports/&lt;slug&gt;_{en,hi,te}.mp4<br/>720x1280 Canvas -> 1080x1920 Export · 30fps · CRF 16-17"]
    MP4 --> GD["gdrive (DoOrDie_Exports)"]
    MP4 --> PP["phone_portal.py (:8787)"]
```

<details>
<summary><b>🧭 Smart Tool Router (Click to expand Best-Tool-Per-Stage table)</b></summary>

| Stage | Primary Tool | Fallback / Offload | Key Spec |
| :--- | :--- | :--- | :--- |
| **Reference RE** | `rea-video` | `Workspace/analyze_all_frames.py` | Full native FPS frame telemetry (`16,186` frames) |
| **3D Engine** | **Tier 1:** Three.js Ultra (`RoundedBoxGeometry` + `EffectComposer`) | **Tier 2:** [colab_t4_gpu_worker.ipynb](Workspace/colab_t4_gpu_worker.ipynb) | `35–42°` 3/4 angles, sliced wall cutaway, grain OFF |
| **2D HUD & Captions** | **HyperFrames** + `hyperframes-registry` | Direct `chrome-headless-shell` | `31.5%` bottom ExtraBold fonts, `1–2 f` bounce settle |
| **Voiceover** | `edge-tts` (`AndrewMultilingual` / `Madhur` / `Mohan`) | CPU-safe VoiceStudio + RAM flush | Spoken number normalization per language |
| **Word Timing** | Native `WordBoundary` (`edge-tts`) | **`SentenceBoundary`** proportional split (Indic priority) / `faster-whisper` | Cached in `Workspace/whisper-cache/` (`HF_HUB_DISABLE_XET=1`) |
| **SFX & Foley** | **`earshot`** (`EARSHOT_THREADS=3`) | `real-sound` deterministic placer | `1.3–1.5 hits/s` (`legacy`), peak-aligned `0–2 f` after visuals |
| **Master & Mux** | [ffmpeg_master.py](Workspace/ffmpeg_master.py) | Direct `ffmpeg` CLI | Pre-AAC `-1.3` to `-1.6 dBTP` -> MP4 `-14.2 LUFS` / `<= -1.0 dBTP`, `+faststart` |
| **Mobile Sync** | `gdrive` (`DoOrDie_Exports`) + [phone_portal.py](Workspace/phone_portal.py) | Manual `Exports/` pull | PIN-gated LAN `http://<LAN-IP>:8787` + Drive URLs |

</details>

---

## 🌐 Trilingual Broadcast Caption Showcase

Native HarfBuzz shaping verified at `1080x1920` using bundled ExtraBold TTFs in [`Workspace/fonts/`](Workspace/fonts/) (zero tofu boxes, clean Devanagari matras/conjuncts & Telugu guninthalu/ottulu):

<table>
  <tr>
    <th align="center">English (<code>Montserrat-ExtraBold.ttf</code>)</th>
    <th align="center">Hindi (<code>NotoSansDevanagari-ExtraBold.ttf</code>)</th>
    <th align="center">Telugu (<code>NotoSansTelugu-ExtraBold.ttf</code>)</th>
  </tr>
  <tr>
    <td align="center"><img src="Workspace/trilingual_test/cap_en.png" alt="English 1080x1920 Caption Sample" width="240"/></td>
    <td align="center"><img src="Workspace/trilingual_test/cap_hi.png" alt="Hindi 1080x1920 Caption Sample" width="240"/></td>
    <td align="center"><img src="Workspace/trilingual_test/cap_te.png" alt="Telugu 1080x1920 Caption Sample" width="240"/></td>
  </tr>
  <tr>
    <td align="center"><code>en-US-AndrewMultilingualNeural</code><br/><code>WordBoundary</code> native · <code>-20.5 LUFS</code> Bus 1 · <code>48.408 s</code> VO</td>
    <td align="center"><code>hi-IN-MadhurNeural</code><br/><code>WordBoundary</code> native · <code>-19.2 LUFS</code> Bus 1 · <code>64.464 s</code> VO</td>
    <td align="center"><code>te-IN-MohanNeural</code><br/><code>WordBoundary</code> native · <code>-19.6 LUFS</code> Bus 1 · <code>58.368 s</code> VO</td>
  </tr>
</table>

---

## 🎧 4-Bus Broadcast Cinema Mix

<div align="center">
<img src="Workspace/assets/audio_architecture.svg" alt="4-Bus Broadcast Cinema Mix Architecture" width="100%"/>
</div>

<details>
<summary><b>🎨 Calibrated Style A &amp; Style B Visual Rules (Click to expand)</b></summary>

- **Style A — 3D Cel-Shaded Cutaway (Primary):**
  - **Camera:** `35–42°` 3/4 perspective choreography (never flat orthographic side-on), `0.15–0.35 %/f` continuous glides, `7–15 f` blur-free whip-pans, zero static holds `>= 4 f`.
  - **Geometry & Post:** Mandatory `RoundedBoxGeometry` / beveled edges, ordered post chain (`ink -> PCFShadowMap + contact shadows -> subtle warm bloom -> NEUTRAL tone map -> grade`, grain OFF). Default HyperFrames composition canvas is `720x1280` (`--scale 1.0`, or `--scale 1.5` native `1080x1920`), exported at `1080x1920` `30 fps`.
  - **Cutaways & Physics:** True sliced 3D front-wall cutaways with thick steel rims and warm `#FFB347` interior glow vs cold exterior environments, articulated cel-shaded characters with expressions, slam squash/bounce + `8 f` shake + seam bursts; diegetic channel handle (`@cosmos-en` / `@gamma-hin` / `@cosmos-tel`) stenciled onto hero hull/prop texture at `12–18%` opacity.
  - **Captions:** Lower-middle **`31.5%` from bottom**, `9 px #0b0a0c` stroke + drop shadow, `1–2` words, `233–267 ms` holds, `1–2 f` bounce settle.
- **Style B — 3D Dollhouse Dual-Tone Cutaway (Secondary):**
  - Minimal ink (`~1.5%`), warm tungsten/wood vs cool indigo-violet lighting, `11–60 f` vertical elevator cranes, **ALL-CAPS** captions at **`40.3%` from bottom** (`433 ms` median holds).

</details>

---

## 🤖 `/swarm` Team Mode & Mobile Delivery

<details>
<summary><b>⚙️ 8 GB RAM Render Lock &amp; 4-Worker Swarm Roles (Click to expand)</b></summary>

1. **`@script-i18n`:** Authors retention scripts (`If you X -> But problem -> So you upgrade -> That's named thing` + callback twist), transcreates idiomatically into `en`/`hi`/`te`, normalizes numbers, and builds `words_<lang>.json` + Bus 1 `vo_<lang>.wav`.
2. **`@scene-3d`:** Authors the Tier 1 Three.js Ultra scene + HyperFrames language captions (or Colab T4 payload via [colab_t4_gpu_worker.ipynb](Workspace/colab_t4_gpu_worker.ipynb)).
3. **`@audio-mix`:** Synthesizes `earshot` foley (`1.3–1.5 hits/s`) and builds the 4-bus mix (`~900 Hz` interior ambience muffle, `0.35 s stop_down` before twists, `-14.2 LUFS` / `-1.0 dBTP`).
4. **`@verifier`:** Runs `hyperframes check --json --safe-zone shorts`, inspects keyframe snapshots + trilingual captions, and verifies final MP4 `ffprobe` & `ebur128` metrics.

**Hardware Mutex:** Scripting, TTS, and `earshot` SFX synthesis run in parallel, while **only ONE Chrome/HyperFrames or FFmpeg encode runs at a time** (3 sequential language renders for `mariana_bedroom`: `4m 55.9s` EN `48.733s`, `6m 25.8s` HI `64.464s`, `5m 58.0s` TE `58.864s`) with `TEMP`/`TMP`/`REMOTION_TMP=E:/doordie/remotion-tmp` and automatic post-export cleanup.

</details>

<details>
<summary><b>📱 Mobile Companion Portal &amp; Scheduled Automation (Click to expand)</b></summary>

- **Google Drive Cloud Sync:** Finished `<slug>_{en,hi,te}.mp4` deliverables auto-upload to `DoOrDie_Exports` via `gdrive` and append share/view links to `Workspace/automation_log.md`.
- **Wi-Fi Mobile Console ([phone_portal.py](Workspace/phone_portal.py)):** Start via [start_phone_portal.bat](Workspace/start_phone_portal.bat) (`0.0.0.0:8787`, 4-digit PIN in `Workspace/.portal_pin`) to drop scripts into `Inputs/`, stream MP4s (`HTTP 206` range), 1-tap download to phone, and watch live logs.
- **Daily Schedule ([daily_automation_prompt.md](Workspace/daily_automation_prompt.md)):** Ready-to-use `/automation` prompt pinned to `CRON_TZ=Asia/Kolkata 0 9 * * *`.

</details>

---

## 🚀 Quick Start

```powershell
# 1. Start the mobile Wi-Fi companion portal (optional, ~21 MB RAM)
E:\doordie\Workspace\start_phone_portal.bat

# 2. Check audio / LUFS verification on any exported Short
python Workspace/ffmpeg_master.py verify Exports/mariana_bedroom_en.mp4 --assert

# 3. Run repo lint & test suite (Windows PowerShell or Linux Make)
./run.ps1 lint; ./run.ps1 test
```

See [AGENTS.md](AGENTS.md), [.agents/skills/studio-pipeline/SKILL.md](.agents/skills/studio-pipeline/SKILL.md), and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for the complete studio contract and license details.
