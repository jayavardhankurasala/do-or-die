# Video 1 Frame-Accurate Visual & Telemetry Notes (`video1.mp4`)

- **Specs:** `1080x1920`, `59.808 fps` (`r_fps=60/1`, `16.72 ms/frame`), `88.444s`, **`5287` / `5287` native frames** inspected across **`53` `10x10` sheets** + **`10` `4x4` burst strips**.
- **Style:** Primary **Style A** (3D Cel-Shaded Cutaway / X-Ray Technical Explainer — armored Storm Chaser truck vs EF5 tornado).

## 1. Frame-Accurate Motion & Camera Grammar
- **Continuous Tracking + Zero Static Holds:** `hold_frames_pct = 3.9%` (`hold_median = 4.0 f` / `66.9 ms`); `true_static_runs >= 4f = 13` (`2.12%` of frames). Camera tracks vehicle continuously or executes smooth orbits/pull-backs.
- **Motion Bursts (`43` bursts: `31` whip-pans, `10` zoom punches, `2` glides):**
  - Median burst duration: **`22.0 f` (`367.8 ms` @ 60fps)**, attack `7.0 f`, release `11.0 f`, `attack/release = 1.0`, `p50 speed = 4.71 px/f`, `p90 = 27.08 px/f`, max `133.71 px/f` (@720p equiv).
  - **Window/Roof Fly-Throughs (Observed in Bursts #03 & #04):** Instead of hard cuts, camera flies directly through the armored side window into the cabin (`f001471–f001478`, `7 f` / `117 ms`) and punches straight out through the roof rack (`f001679–f001681`, `3 f` / `50 ms`).
  - **360° Turret Spin & Orbits:** Rapid chassis/camera orbits (`f00011–00025`, `f00543–00580`, `f00839–00863`, `f03113–03122`, `f04096–04185`, `f04373–04395`, `f05240–05254` post-storm whip-pan over `15 f` / `250 ms`).
  - **Impact Shakes (`3` detected + debris/storm rumble):** `f00333–00385` debris hits, `f00921–00930` windshield rock shatter, `f04581–04586` (`6 f` / `100 ms`) anchor-spike piston strike, and sustained EF5 rumble (`f05067–05239`).

## 2. Cutaways, X-Ray Fades & Prop Reveals (`68` reveal bursts, median `9.5 f` / `158.8 ms`)
- **Sequential Snap-On Assembly (`>>` Speed-Up Montages):**
  - Sheet-metal panels snap sequentially (`f00023–00159`, `6–15 f` per panel); roll-cage tubes weld with orange starbursts (`f00592–00730`); wedge armor plates drop (`f00731–00800`); 5 alternating glass/plastic window layers drop from top (`f01018–01142`); 4 red/silver anchor spikes unfold (`f04465–04500`).
  - `>>` speed badge active during rapid assembly: `f00028–00159`, `f00588–00810`, `f01018–01142`. `<<` rewind badge during roll-upright rewind: `f03579–03604` (`f03582–03592` truck un-flips in `11 f`).
- **Translucent X-Ray Shell (`f02566–f03112`):**
  - Armor cross-fades across **`5 f` (`83 ms`)** (`f02566–02570`) to `~25–35%` translucent grey ghost with faint ink lines, exposing orange roll cage (`#C96D24`) and opaque sky-blue V8 (`#5C9BD1`).
  - Propane cylinder rises in `6 f` (`f02721–02726`), orange line draws in `13 f` (`f02723–02735`); engine heats blue -> red (`f02826–02845`, `20 f`), water tank pops in `10 f` (`f02874–02883`), cools back to blue (`f02948–02975`). Dissolves solid over `10 f` (`f03103–03112`).
- **Earth Cross-Section Cutaway (`f04541–04995`):**
  - Lower `40%` transitions to green topsoil + brown soil with pebble/root lines (`f04541–04550`); piston slams spike down (`f04576–04583`, `8 f` strike) with erupting dirt/grass clods.
- **2D Analogy Overlays & Color Highlights:**
  - `POLICE` riot shield rises with `3–4 f` settle (`f01178–01192`), 5-layer exploded sandwich + 5 phones (`f01277–01453`).
  - Umbrella + lift arrows (`f03447–03497`, snaps inside-out `f03469–03486`); wet wooden table + sliding glass (`f04255–04388`).
  - Golden-amber highlight washes on hero component during callout: `ARMOR` (`f00814–00858`), `IMAX TURRET` (`f02182–02270`), `SKIRTS` (`f04026–04090`).

## 3. Callouts & Captions (Native 60fps Precision)
- **Callout Badges (Bold Yellow-Gold `#F2C94C`–`#FBBF24`, Thick Black Stroke):**
  - Typewriter letter-by-letter pop-in over `4–13 f` (`67–217 ms`): `STORM CHASER` (`f00177–00189`, exits `f00249–00257`), `ARMOR` (`f00817–00821`), `IMAX TURRET` (`f02185–02195`), `PROPANE` (`f02735–02738`), `WATER` (`f02885–02888`), `x2 POWER` (`f03038–03048`), `SKIRTS` (`f04026–04032`), `ANCHOR SPIKES` (`f04933–04940`), animated `14 -> 250 mph` counter (`f05067–05135`) + red `EF5` (`f05153–05157`), both exit over `4–7 f` (`f05238–05244`).
- **Captions:** `405` word/phrase pops (`4.58/s`), `95.4%` frame coverage, centered at `67.0%–69.8%` from top (`31.6%` from bottom).
  - **Hold per word:** median **`11.0 f` (`183.9 ms`)**, IQR `6.0–17.0 f` (`100–284 ms`).
  - **Pop behavior:** `28.3%` pure 1-frame snap; `bounce_settle_median = 2.0 f` (`~33 ms` @60fps). Captions pause cleanly during major title highlights (`STORM CHASER`, `ARMOR`, `IMAX TURRET`, `SKIRTS`, `ANCHOR SPIKES`).

## 4. Audio-Visual Sync
- `188` audio onsets (`2.13/s`), `114` strong SFX (`1.29/s`), `-14.2 LUFS` / `-0.7 dBTP`.
- `motion_peaks_vs_all_onsets`: median **`-26.7 ms`** (~1.5 frames visual lead before audio peak), `55.8%` within `±100 ms` (`39.5%` within `±50 ms`).
- `object_reveals_vs_sfx`: median **`-1.7 ms`** (dead-locked within 1 frame).
- `caption_pops_vs_all_onsets`: median **`+13.3 ms`** (<1 frame @60fps).
