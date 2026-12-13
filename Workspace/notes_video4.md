# Video 4 Frame-Accurate Visual & Telemetry Notes (`video4.mp4`)

- **Specs:** `720x1280`, `30.0 fps` (`33.33 ms/frame`), `103.210s`, **`3094` / `3094` native frames** inspected across **`31` `10x10` sheets** + **`4x4` burst strips**.
- **Style:** Primary **Style A** (3D Cel-Shaded Cutaway / Pet Titanoboa Growth Escalation).

## 1. Frame-Accurate Motion & Camera Grammar
- **Zero Hard Cuts (`0` cuts `>0.25`):** Continuous dolly zooms, lateral wall-off room pans, `>>` speed-up construction montages, and seamless loop-back fly-through (`f03075–03094`, `20 f` / `667 ms`, pond -> cutaway kitchen -> bedroom desk matching `f00001`).
- **Hold vs Motion:** `hold_frames_pct = 11.3%` (`29` holds, median `3.0 f` / `100.0 ms`); `true_static_runs >= 4f = 10` (`4.49%` of frames — tight holds during PiP diagram cards & scale readouts).
- **Motion Bursts (`31` bursts: `23` whip-pans/fast room glides, `6` zoom punches, `2` glides):**
  - Median burst duration: **`16.0 f` (`533.3 ms`)**, attack `9.0 f`, release `6.0 f`, `attack/release = 1.0`, `p50 speed = 6.34 px/f`, `p90 = 44.72 px/f`, max `158.85 px/f`.
  - **Key Zoom Punches & Fast Pans:** Bulb-burn punch-in `f00650–00652` (`3 f`!) holding tight `30 f`, punch-out `f00682–00688` (`7 f`); `>>` cutaway house pullback (Burst #06 `f01232–01247`, `15 f` / `500 ms` across bathroom -> bedroom -> kitchen -> patio -> pit); `14`-person pullback `f02026–02064` (`39 f`); amber pond dissolve `f02133–02137` (`5 f`); ambush lunge impact (`f02495–02505`).
  - **Creeping Push-In:** Slow `294 f` (`9.8s`) continuous push-in on wading owner before snake ambush (`f02201–02494`).

## 2. PiP Inset Cards, Speed Badges (`>>`), Cutaways & Callouts (`60` reveal bursts, median `8.0 f` / `266.6 ms`)
- **PiP Inset Diagram Cards (Smooth 3–5f Scale-Up / 2–3f Scale-Down):**
  - PiP #1 `<<` Rewind Card (`f00200–00219`, `20 f` total): scales up `f00200–00203` (`4 f`), shows lid escape + `<<` badge (`f00212–00218`), scales down `f00218–00219` (`2 f`).
  - PiP #2 `Hooked Teeth` (`f00898–00968`, `71 f` / `2.37s`): scales up `f00898–00900` (`3 f`), label pops `f00902–00903` (`2 f`), scales down `f00966–00968` (`3 f`).
  - PiP #3 `90°F / 32°C` Jungle (`f02774–02881`, `108 f` / `3.60s`): scales up `f02774–02778` (`5 f`), temp text pops `f02819–02820` (`2 f`), scales down `f02879–02881` (`3 f`).
- **6 Speed-Up `>>` Montages:** `f01230–01319` (`90 f` pond build), `f01638–01700` (`63 f` tall fence), `f01739–01807` (`69 f` growth/house), `f02065–02106` (`42 f` roof flyover), `f02519–02560` (`42 f` dock build), `f02891–03076` (`186 f` greenhouse + day/night cycle).
- **Cutaways & Heat Lamps:** Wall-off kitchen & bedroom cutaway traversed 3 times (`f01235–01259`, `f01426–01628`, `f03084–03094`); warm heat-lamp cone glows inside tank (`f00556–01085`) and over winter dock (`f02648–02890`).
- **Callout Labels (2–5f Pop-In / 3–6f Shrink-Out):** `Cold-blooded` (`f00422–00534`), `Heat lamp` (`f00560–00609`), `Thermostat` (`f00772–00805`), `40 ft / 12 m` (`f01820–01903`), live LCD scale `0.00 -> 1+ TON / 900+ kg` (`f01875–01969`), red `!` alert (`f02460–02499`), `Dock` (`f02568–02602`), `Greenhouse` (`f03034–03075`).

## 3. Captions, Ink & Audio-Visual Sync
- **Captions:** `345` word/phrase pops (`3.34/s`), `96.7%` frame coverage, centered at `67.2%–69.8%` from top (`31.5%` from bottom).
  - **Hold per word:** median **`7.0 f` (`233.3 ms`)**, IQR `5.0–11.0 f` (`167–367 ms`), `55.9%` 1-frame snap (`bounce_settle_median = 1.0 f`).
- **Ink:** Uniform crisp black ink (`~2–2.5 px` @1080p, `1.84%` pixel share) across cutaway walls, furniture, snake pattern, and PiP borders.
- **Audio-Visual Sync:** `210` onsets (`2.03/s`), `132` strong SFX (`1.28/s`), `-14.3 LUFS` / `-0.6 dBTP`. `caption_pops_vs_all_onsets` median **`-6.7 ms`** (`41.4%` within `±100 ms`); `object_reveals_vs_sfx` median **`-51.7 ms`** (~1.5f visual lead before SFX peak).
