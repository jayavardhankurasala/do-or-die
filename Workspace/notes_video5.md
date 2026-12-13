# Video 5 Frame-Accurate Visual & Telemetry Notes (`video5.mp4`)

- **Specs:** `720x1280`, `30.0 fps` (`33.33 ms/frame`), `61.089s`, **`1829` / `1829` native frames** inspected across **`19` `10x10` sheets** + **`4x4` burst strips**.
- **Style:** Secondary **Style B** (3D Dollhouse Dual-Tone Cutaway — underground secret gaming bunker beneath bed).

## 1. Frame-Accurate Motion & Camera Grammar
- **Zero Hard Cuts (`0` cuts `>0.25` and `>0.12`):** Entire 61s short runs as one continuous multi-floor camera choreography.
- **Hold vs Motion:** `hold_frames_pct = 3.0%` (`7` holds, median `4.0 f` / `133.3 ms`); `true_static_runs >= 4f = 1` (`0.33%` of frames — camera/characters almost never freeze).
- **Motion Bursts (`24` bursts: `15` whip-pans/fast cranes, `9` zoom punches):**
  - Median burst duration: **`37.5 f` (`1249.9 ms`)**, attack `25.5 f`, release `16.5 f`, `attack/release = 1.0` (symmetric ease-in-out), `p50 speed = 5.83 px/f`, `p90 = 36.82 px/f`, max `172.98 px/f`.
  - **Elevator Cranes (Vertical Floor-to-Floor):**
    - Down into soil pit: `f00073–00100` (`28 f` / `0.93s`).
    - Up to two-story cutaway: `f00231–00290` (`60 f`), `f00612–00630` (`19 f`), `f01110–01134` (`25 f`), `f01226–01237` (`12 f`).
    - Down into bunker: `f00463–00478` (`16 f`), `f01190–01200` (`11 f`), `f01533–01545` (`13 f`).
  - **Horizontal Room Glides & Final Twist Reveal:**
    - Bunker glide: `f00141–00180` (`40 f`).
    - Hallway breaker glide: `f00763–00786` (`24 f`); diagonal down-left to garage tunnel: `f00862–00875` (`14 f`); return tunnel glide: `f00974–00999` (`26 f`).
    - **Second-Bunker Callback Twist (`f01601–01660`, `60 f` / `2.0s`):** Horizontal glide right across soil divider (`f01601–01614`, `14 f`) followed by wide pull-back revealing parents' bedroom above Dad's secret underground bunker (`f01615–01660`).

## 2. Dual-Tone Lighting & Frame-Locked Prop Snaps (`26` reveal bursts, median `15.5 f` / `516.6 ms`)
- **No World Ink Outlines:** Clean beveled 3D diorama (`1.49%` edge dark share); depth separated by contact AO, floor-joist slices, and strong **warm-vs-cool dual-tone lighting** (`luma_p50 = 0.317`, `p5 = 0.159`, `sat_p90 = 0.679`).
  - **Warm Zone:** Upper bedroom tungsten (`#884929`, `#897568`), hallway doorway tungsten spill behind Mom (`f00278+`, `f01263+`, `f01443+`), and Dad's warm amber-gold bunker (`f01658–01829`).
  - **Cool Zone:** Blue screen glow leaking through floor cracks (`f00227–00356`), pink/blue-violet LED monitor bounce inside teen's bunker (`#292436`, `#5d6a95`, `#8595bd`), cool blue fan breeze (`f01189+`), and cool blue-grey parents' bedroom (`f01624–01829`).
  - **Reactive Monitor Flashes:** Red flash on rage scream (`f00729–00753`, `25 f`); yellow-gold flash on victory (`f01559–01568`, `10 f`).
- **Exact Prop-Snap Timing (0–1 Frame Before Trigger Word):**
  - Black blankets line walls & kill floor light leak: `f00357` (1f before `WITH BLACK`).
  - Egg-crate acoustic foam snaps on: `f00659` (exact frame of `EGG-CRATE`).
  - Ventilation pipe snaps in: `f01112` (exact frame of `A PIPE`); computer fan snaps on: `f01156` (`COMPUTER FAN`).
  - Pillow decoy snaps under blanket: `f01326` (1f before `DUMMY IN`); wig snaps on: `f01374` (`WIG`).
  - Mom bolts upright awake in bed: `f01786` (exact frame of `WOKE UP`).

## 3. ALL-CAPS Captions & Audio-Visual Sync
- **Captions:** `134` phrase pops (`2.19/s`), `99.9%` frame coverage, pure white **ALL-CAPS** geometric sans with crisp black drop-shadow/stroke.
  - **Position:** Measured band **`58.6%–60.8%` from top (`39.2%–41.4%` from bottom, center `40.3%`)** — visually confirmed in Burst #02 (`f000200`) sitting slightly above center-lower-third (higher than Style A's `31.5%` from bottom).
  - **Hold & Pop:** Median **`13.0 f` (`433.3 ms`)**, IQR `10.2–17.0 f` (`340–567 ms`), `47.3%` 1-frame snap, `bounce_settle_median = 2.0 f` (`67 ms`).
- **Audio-Visual Sync:** `143` onsets (`2.34/s`), `89` strong SFX (`1.46/s`), `-14.1 LUFS` / `-3.0 dBTP`. `caption_pops_vs_all_onsets`: median **`-46.7 ms`** (~1.4f visual lead), `48.5%` within `±100 ms`; `motion_peaks_vs_all_onsets`: median **`-38.3 ms`** (~1.1f visual lead).
