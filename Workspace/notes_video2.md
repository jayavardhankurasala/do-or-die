# Video 2 Frame-Accurate Visual & Telemetry Notes (`video2.mp4`)

- **Specs:** `720x1280`, `30.0 fps` (`33.33 ms/frame`), `105.897s`, **`3174` / `3174` native frames** inspected across **`32` `10x10` sheets** + **`4x4` burst strips**.
- **Style:** Primary **Style A** (3D Cel-Shaded Cutaway / Suburban Backyard Alien Story).

## 1. Frame-Accurate Motion & Camera Grammar
- **Zero Hard Cuts (`0` cuts `>0.25`):** Continuous multi-zone lateral pans & dolly glides linking Crater Yard <-> Pond <-> Deck <-> Cutaway Kitchen <-> Porch <-> Driveway <-> Neighbor Fence <-> Final Terrarium Pull-Back.
- **Hold vs Motion:** `hold_frames_pct = 1.6%` (`9` holds, median `3.0 f` / `100.0 ms`); `true_static_runs >= 4f = 2` (`0.50%` of frames — virtually zero dead-still frames).
- **Motion Bursts (`30` bursts: `20` whip-pans, `7` glides, `3` zoom punches):**
  - Median burst duration: **`38.0 f` (`1266.6 ms`)**, attack `18.0 f`, release `19.5 f`, `attack/release = 1.02` (symmetric ease-in-out), `p50 speed = 9.97 px/f`, `p90 = 36.05 px/f`, max `172.27 px/f`.
  - **Whip-Pan Examples (Verified in Burst #04):** Fast lateral pan from pizza-stacked porch (`f001157`) back to dome (`f001164`) completes cleanly in **`7 f` (`233 ms`)** with zero synthetic motion-blur smear; neighbor-to-street pan (`f002235–02255`, `21 f`); gate-to-yard whip (`f002358–02364`, `7 f`).
  - **Impact Shakes (`6` detected):** UFO crash explosion (`f00032–00046`, `15 f` / `500 ms`), giant alien footsteps (`f002016–02020`, `f002030–02035`, `f002660–02663`), SUV hoist/hurl (`f002673–02700`).
  - **Terrarium Pull-Back Callback & Loop (`f03085–f03174`):** Pull-back starts `f03085` (`102.80s`), reveals full purple bedroom + glass terrarium by `f03115` (`30 f` / `1.0s`), then rapid loop zoom-in (`f03160–03170`, `11 f`) returns to backyard as UFO re-enters top-left (`f03172–03174`).

## 2. Lighting Shifts & Prop Reveals (`57` reveal bursts, median `13.0 f` / `433.3 ms`)
- **Day <-> Night Cycles (Visual Time-Passing):**
  - Day -> Night #1: `f00930–00953` (`24 f` / `0.80s`, warm yellow house windows pop on `f00938+`); Night -> Day #1: `f01067–01086` (`20 f`).
  - Day -> Night #2: `f01245–01265` (`21 f`); Night -> Day #2: `f01504–01506` (`3 f` rapid pan exit).
  - Day -> Night #3: `f02720–02724` (`5 f`); UFO star orb flare (`f02785–02846`) -> Mothership + green-yellow tractor beam (`f02892–02982`) -> full-frame yellow-green flash (`f02983–02991`, `9 f`) -> daylight (`f02994`).
- **Callout Badges (Verified in Burst #01):**
  - `Bubble` (`f00389–00428`): Letter-by-letter pop-in `f00389–00396` (`8 f`), squashes/flattens out `f00426–00428` (`3 f`).
  - `6x` (`f00586–00626`): Bold red pop-in `f00586–00588` (`3 f`).
  - `x1 -> x40` pizza counter (`f01107–01156`, `50 f` / `1.67s`): Increments ~1–2 counts per frame matching falling pizza boxes.
  - `BOUNCE HOUSE / NO SHOES` sign (`f02406–02410`, `5 f` drop-in) + balloon cluster pop-up (`f02410–02412`).

## 3. Captions, Ink & Audio-Visual Sync
- **Captions:** `389` word/phrase pops (`3.67/s`), `99.4%` frame coverage, centered at `67.2%–69.8%` from top (`31.5%` from bottom).
  - **Hold per word:** median **`7.0 f` (`233.3 ms`)**, IQR `4.0–10.0 f` (`133–333 ms`), `54.6%` 1-frame snap, `bounce_settle_median = 1.0 f`.
- **Ink:** Uniform crisp black vector outlines (`~2–3 px` @1080p, `4.81%` pixel share) across characters, fence slats, kitchen cutaway, and props.
- **Audio-Visual Sync:** `236` onsets (`2.23/s`), `133` strong SFX (`1.26/s`), `-14.3 LUFS` / `-0.2 dBTP`. `motion_peaks_vs_all_onsets` median **`0.0 ms`** (`43.3%` within `±100 ms`); `caption_pops_vs_all_onsets` median **`-6.7 ms`** (`43.2%` within `±100 ms`); `object_reveals_vs_sfx` median **`-16.7 ms`** (~0.5f visual lead).
