# Lighting & Atmosphere (Calibrated to 5 Reference Videos)

Measured from `459` extracted frames (`Workspace/refs_metrics.json`) and sequential inspection of all `26` contact sheets.

## 1. Lighting Modes by Style

| Mode | Representative Frames | Luma `p5` / `p50` / `p95` | Key & Shadow Character | Stack Preset (`lights.ts`) |
| :--- | :--- | :--- | :--- | :--- |
| **Style A — Storm / Overcast Exterior (`video1`)** | `video1` f000–089 | `0.186` / `0.498` / `0.679` | Soft diffuse cool-grey storm sky (`#958a79` / `#6d7477`), directional rain streaks, lifted non-ink darks (`p5 = 0.204`), warm orange accents (`PROPANE`, `x2 POWER`) pop cleanly | `hemisphere`: sky `#989da4`, ground `#5a6050`; `dir`: soft warm-neutral `[1.25, 1.22, 1.18]`, shade lift `[0.12, 0.13, 0.14]` |
| **Style A — Bright Suburban / Terrarium Day (`video2`, `video3`, `video4`)** | `video2` f000–030, `video4` f000–099 | `0.157–0.241` / `0.448–0.497` / `0.672–0.860` | Clean two-tone cel light: bright sunlit tops, colored non-black shadows (`non-ink p5 = 0.200–0.271`), crisp blob + directional contact shadows, warm indoor lamp pools (`video4` heat lamp f019–024) | `day`: lit `[1.52, 1.48, 1.36]`, shade `[0.34, 0.34, 0.42]`, lift `[0.06, 0.07, 0.11]`; sky `#5e93d9 -> #b8d0ec` |
| **Style A — Night / UFO Reveal (`video2`, `video3`)** | `video2` f032–036 & f091–099, `video3` f023–025 & f082–086 | Deep navy `#172557` / `#33465b` | Blue-indigo night ambient, bright emissive beams/lamps (`video2` yellow-green tractor beam, `video3` starry tank backdrop) | `night`: sky `#172557 -> #33465b`, ambient `[0.22, 0.28, 0.48]`, local point/spot emissive pools |
| **Style B — Dual-Tone Cutaway (`video5`)** | `video5` f000–060 | `0.159` / `0.317` / `0.650` | **Warm-vs-Cool split:** upper room & earth lit warm (`#884929` / `#897568`, doorway tungsten spill); underground room lit by saturated cool blue-violet monitor/LED (`#8595bd` / `#5d6a95` over `#292436`), driving `sat_p90 = 0.679` | Dual-zone lighting: upper warm point/hemi (`#ffcc99`) + lower cool screen area/point (`#6688ff` / `#8855dd`), `p5` lifted to `~0.16` |

## 2. Non-Negotiable Lighting Rules (Full-FPS Verified)
1. **Never Crush Shadows:** Across all 5 videos, `luma_p5` stays between `0.157` and `0.241` (`non_ink_luma_p5` `0.200–0.271` in Style A; `0.160` in Style B). Shadows are tinted slate, olive-green, or deep violet (`#292436`, `#382d3a`, `#172557`)—never pure `(0,0,0)`.
2. **Lighting Shifts Signal Story Beats:** Day<->Night transitions execute smoothly over `5–24 f` (`video2` `f00930–00953`, `f01245–01265`, `f02720–02724`; `video3` `8` lighting arcs across `93s`; `video4` winter dock + greenhouse night cycle `f02989–03018`), while component/screen flashes run `10–45 f` (`video1` golden armor `f00814–00858`, lightning wash `f02045–02066`; `video5` red scream monitor flash `f00729–00753` `25 f`, gold win flash `f01559–01568` `10 f`).
3. **Glow Only on Real Light Sources:** Heat lamp cones (`video4` `f00556–01085`, `f02648–02890`), UFO orb & beam (`video2` `f02785–02991`), golden hand aura (`video3` `f01757–01783` `27 f`), and monitor bounce (`video5`) use additive/bloom glow; matte walls and faces stay sharp.
