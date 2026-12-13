# Reference Style Notes (Full Native-FPS Calibrated, 5 Reference Videos)

Derived from **100% native-frame analysis (`16,186` frames)** (`Workspace/analyze_all_frames.py`, `Workspace/all_frames_telemetry.json`) and sequential inspection of all **`164` `10x10` contact sheets** + **`50` `4x4` burst strips** (`Workspace/notes_video1..5.md`).

---

## 1. Corpus Overview & Native-FPS Telemetry

| Video | Style | Resolution / FPS | Native Frames | Hard Cuts (`>0.25`) / Soft (`>0.12`) | Motion Bursts (`med dur` / `Atk:Rel`) | True Static `>=4f` | Luma `p5` / `p50` / `p95` | Captions (`pops/s` / `med hold` / `pos from bot`) | Audio LUFS / Onsets/s (SFX/s) | Reveal->SFX Sync Med |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `video1.mp4` | **Style A** (Storm Chaser) | `1080x1920` @ `59.808` | `5287` | `2` / `7` | `43` (`22.0f` `368ms` / `1.00`) | `2.12%` | `0.186` / `0.498` / `0.679` | `4.58/s` / `11.0f` (`184ms`) / `31.6%` | `-14.2` / `2.13` (`1.29`) | `-1.7 ms` |
| `video2.mp4` | **Style A** (Backyard Alien) | `720x1280` @ `30.0` | `3174` | `0` / `1` | `30` (`38.0f` `1267ms` / `1.02`) | `0.50%` | `0.157` / `0.497` / `0.860` | `3.67/s` / `7.0f` (`233ms`) / `31.5%` | `-14.3` / `2.23` (`1.26`) | `-16.7 ms` |
| `video3.mp4` | **Style A** (Humanville) | `720x1280` @ `30.0` | `2802` | `5` / `13` | `30` (`25.0f` `833ms` / `0.98`) | `2.07%` | `0.184` / `0.448` / `0.672` | `3.35/s` / `8.0f` (`267ms`) / `31.5%` | `-14.1` / `2.24` (`1.29`) | `-26.7 ms` |
| `video4.mp4` | **Style A** (Pet Anaconda) | `720x1280` @ `30.0` | `3094` | `0` / `1` | `31` (`16.0f` `533ms` / `1.00`) | `4.49%` | `0.241` / `0.484` / `0.745` | `3.34/s` / `7.0f` (`233ms`) / `31.5%` | `-14.3` / `2.03` (`1.28`) | `-51.7 ms` |
| `video5.mp4` | **Style B** (Dollhouse) | `720x1280` @ `30.0` | `1829` | `0` / `0` | `24` (`37.5f` `1250ms` / `1.00`) | `0.33%` | `0.159` / `0.317` / `0.650` | `2.19/s` / `13.0f` (`433ms`) / `40.3%` | `-14.1` / `2.34` (`1.46`) | `+133.3 ms` *(cap `-46.7ms`)* |

---

## 2. Primary Style A — 3D Cel-Shaded Cutaway (`video1`–`video4`)

1. **Crisp Black Outlines + Cel Shading:** Near-black `#0b0a0c` lines (`~2–3.5 px` @1080p, `1.84%–4.81%` pixel share), non-ink `Y' p5 = 0.200–0.271` (never crushed black), `Y' p50 = 0.448–0.498`.
2. **Cutaways, X-Ray & Fly-Throughs:**
   - Translucent X-ray shell fades in over **`5 f` (`83 ms` @60fps)** and dissolves solid over **`10 f` (`167 ms`)** (`video1`).
   - Camera fly-throughs across windows/roofs execute in **`3–7 f` (`50–117 ms` @60fps)** (`video1`); lateral whip-pans execute cleanly in **`7–15 f` (`233–500 ms` @30fps)** with zero synthetic blur (`video2`, `video4`).
   - Vertical soil cross-sections (`video1` `f04541+`, `video3`) and wall-off house interiors (`video4`, `video2`) expose mechanism/story depth without hard cuts.
3. **PiP Cards, Callouts & Speed Badges:**
   - PiP inset cards (`video4`) scale up in **`3–5 f`**, scale down in **`2–3 f`**.
   - Yellow-gold/cyan/red black-stroked callouts type in letter-by-letter over **`4–13 f` (`67–217 ms`)** (`Bubble` `8 f`, `ARMOR` `5 f`, `IMAX TURRET` `11 f`, `STORM CHASER` `13 f`) and shrink out over **`3–9 f`**, often paired with a golden-amber highlight wash on the target prop (`video1`).
   - `>>` speed badge marks construction montages (`42–186 f` @30fps / `93–223 f` @60fps); `<<` marks rewinds.
4. **Captions (Style A):** Lower-middle **`31.5%–31.6%` from bottom** (`67.0%–69.8%` from top), `1–2` lowercase white bold sans words (`3.34–4.58 pops/s`), **`7–8 f` (`233–267 ms`)** @30fps / **`11 f` (`184 ms`)** @60fps median hold, `28%–56%` 1-frame snap (`1–2 f` settle). Hide captions during major full-frame title cards (`STORM CHASER`, `ARMOR`, `IMAX TURRET`, `SKIRTS`, `ANCHOR SPIKES`).
5. **Dominant Hex Palettes:** Storm `#99a559`, `#54565b`, `#958a79`, `#6d7477`, `#5a3623`; Suburban/Terrarium `#4d944d`, `#769c55`, `#c3b493`, `#b78c64`, `#8a674b`, `#58737c`; Night `#172557`, `#33465b`.

---

## 3. Secondary Style B — 3D Dollhouse Dual-Tone Cutaway (`video5`)

1. **Multi-Story Diorama (No World Ink):** Sliced bedroom + joists + soil + bunker (`1.49%` edge dark share), traversed by symmetric ease-in-out vertical elevator cranes (`11–60 f`) and horizontal room glides (`14–40 f`).
2. **Warm-vs-Cool Dual-Tone Lighting:** Warm upper tungsten/soil (`#884929`, `#897568`, `#426669`) vs deep violet-indigo bunker (`#292436`, `#56484b`) and cool blue-violet monitor bounce (`#8595bd`, `#5d6a95`), pushing `sat_p90 = 0.679` while keeping `luma_p50 = 0.317` (`p5 = 0.159`). Reactive monitor flashes (`red` `25 f` on scream, `gold` `10 f` on win).
3. **Frame-Locked Prop Snaps:** Blankets (`f00357`), acoustic foam (`f00659`), pipe (`f01112`), fan (`f01156`), pillow decoy (`f01326`), wig (`f01374`), and mom waking (`f01786`) snap on **`0–1 f` (`0–33 ms`) BEFORE** the trigger word.
4. **Captions (Style B):** **ALL-CAPS** white bold sans (`2.19 pops/s`), **`40.3%` from bottom** (`58.6%–60.8%` from top), **`13.0 f` (`433 ms`)** median hold (`7–28 f`), `47.3%` 1-frame snap (`2.0 f` settle).

---

## 4. Exact Retention Script Formula & Audio-Visual Sync

- **Hook (`0–4s`):** Immediate second-person `"If you [X]..."` starting within `frame 1–6` (`video1` `f00006`, `video2` `f00005`, `video3` `f00001`, `video5` `f00003`).
- **Escalation Loop (`4–7s` beats):** `"But [problem] -> So you [fix] -> That's [named thing]"` — every beat lands a visual prop change, camera move, lighting shift, or badge **`0–2 frames` (`0–50 ms`) BEFORE** its speech/SFX onset.
- **Callback Twist / Seamless Loop (`final 4–7s`):** Reframe the entire world (`video2` terrarium pull-back `f03085–3115`, `video5` second bunker pull-back `f01601–1660`) or fly seamlessly back to frame 1 (`video3`, `video4`).
- **Audio Master Target:** **`-14.0 LUFS`** (`-14.1` to `-14.3` measured), LRA `1.9–3.9 LU`, ceiling **`-1.0 dBTP`**, `1.26–1.46` strong SFX transients/s (`2.03–2.34` onsets/s).
