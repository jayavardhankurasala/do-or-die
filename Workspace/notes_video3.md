# Video 3 Frame-Accurate Visual & Telemetry Notes (`video3.mp4`)

- **Specs:** `720x1280`, `30.0 fps` (`33.33 ms/frame`), `93.481s`, **`2802` / `2802` native frames** inspected across **`29` `10x10` sheets** + **`4x4` burst strips**.
- **Style:** Primary **Style A** (3D Cel-Shaded Cutaway / Terrarium "Humanville Pop. 20" Escalation).

## 1. Frame-Accurate Motion, Cuts & Transitions
- **Hybrid Cuts + Continuous Camera Moves:** Unlike `video2/4/5` (0 hard cuts), `video3` mixes `5–11` hard cuts/lighting cuts with rapid cranes, pans, and cross-dissolves:
  - Hard cuts (`gt(scene,0.25)`): `f01090` (`36.30s` clock `12:00`), `f01143` (`38.07s` plaza table), `f01784` (`59.43s` altar street), `f02145` (`71.47s` exterior front glass), `f02263` (`75.40s` wide room lid drop) — plus localized/angle cuts at `f00603`, `f00632`, `f00763`, `f01585`, `f02412`, `f02582`, `f02641`.
  - **Double-Exposure Crossfade (Burst #01):** `f00192–00196` (`5 f` dissolve to empty beds), `f00217–00253` (`37 f` / `1.23s` layered ghosted crowd crossfade into TV remote tug-of-war).
  - **Warm Cream-White Flash Transition:** `f01351–01357` (`7 f` / `233 ms`) bridges table removal (`f01315–01350`) to boss megaphone + fork catapult war (`f01357`).
- **Hold vs Motion:** `hold_frames_pct = 4.5%` (`16` holds, median `5.5 f` / `183.3 ms`); `true_static_runs >= 4f = 8` (`2.07%` of frames).
- **Motion Bursts (`30` bursts: `24` whip-pans/fast cranes, `6` glides):**
  - Median burst duration: **`25.0 f` (`833.2 ms`)**, attack `9.5 f`, release `10.0 f`, `attack/release = 0.98`, `p50 speed = 7.12 px/f`, `p90 = 38.78 px/f`, max `217.37 px/f`, `5` impact shakes (`f00633` wall collapse, etc.).
  - **Loop-Back Ending (`f02737–f02802`):** Alien hand lifts lone red-shirt human over 5 beds (`f02760–02802`), matching `f00001`.

## 2. Cutaways, Comic Bubbles, Icon Callouts & Lighting (`57` reveal bursts, median `10.0 f` / `333.3 ms`)
- **Terrarium Cutaway Cross-Section:** Front glass wall + lower brown soil slab (`f00521–00602` tunnel digging cutaway; `f02145–02262` front glass `"FREE US"` pepperoni letters).
- **Comic Speech Bubbles & Icon Trade Bubbles:**
  - `TRADE` booth icon bubbles (`f00873–01021`): `[pizza] -> [blankets]` (`f00873–00921`), `[pizza] -> [shoe]` (`f00922–00949`), `[pizza] -> [remote]` (`f00950–01021`).
  - Speech bubbles: `I'M THE BOSS!` pops in `f01188–01200`, cycles `SALUTE ME! NOW!` (`f01228–01270`), `OBEY THE BOSS!` (`f01271–01320`); `HE LOCKED US IN!` with padlock icon (`f02069–02144`, turns pink/lavender at `f02096`).
- **Golden Aura & Lighting Arc:**
  - `8` distinct lighting shifts across 93s (Night `0–12s` -> Day `12.1–22.7s` -> Night `22.7–25.4s` -> Day `25.4–37s` -> Moody Trade Booth `37–38s` -> Day `38–59.4s` with golden sunbeam aura `f01757–01783` [`0.87s`] -> Dawn `71.5–77.1s` -> Night `77.1–86s` -> Morning `86–93.4s`).

## 3. Captions, Ink & Audio-Visual Sync
- **Captions:** `313` word/phrase pops (`3.35/s`), `99.7%` frame coverage, centered at `67.2%–69.8%` from top (`31.5%` from bottom).
  - **Hold per word:** median **`8.0 f` (`266.6 ms`)**, IQR `5.0–11.0 f` (`167–367 ms`), `51.0%` 1-frame snap (`bounce_settle_median = 1.0 f`).
- **Ink:** Crisp uniform black outlines (`~2–3 px` @1080p, `3.28%` pixel share) on 2D crowd/alien cards, speech bubbles, and 3D miniature houses.
- **Audio-Visual Sync:** `209` onsets (`2.24/s`), `121` strong SFX (`1.29/s`), `-14.1 LUFS` / `-0.7 dBTP`. `caption_pops_vs_all_onsets` median **`0.0 ms`** (`45.0%` within `±100 ms`); `object_reveals_vs_sfx` median **`-26.7 ms`** (~0.8f visual lead).
