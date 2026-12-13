# Depth, Atmosphere & Framing (Calibrated to 5 Reference Videos)

## 1. Visual Depth & Framing Rules (Observed Across 459 Frames)

| Feature | Style A (`video1–4`) | Style B (`video5`) | Implementation Target |
| :--- | :--- | :--- | :--- |
| **Aspect / Resolution** | `1080x1920` (`video1`) / `720x1280` (`video2–4`) | `720x1280` | Render `1080x1920` (scale `1.3333` for 2K final) |
| **Background DOF** | Subtle / selective on close-ups (`video1` storm background, `video4` bathroom/pond edges); wides & cutaways remain crisp so labels stay legible | Soft falloff in deep soil & upper room edges while active floor stays sharp | `lensblur.ts` `cInf = 8–12 px` @1080 on hero CU/MS; `0–4 px` on wides, diagrams & cutaway cross-sections |
| **Cutaway Planes** | Vertical earth cross-section (`video1` f077–084, `video3` lower front soil slab) & removed near wall (`video4` f048–054) | Full dollhouse cross-section slicing floor joists + earth strata (`video5` f002–059) | Clip near wall / use clean vertical soil slice facing camera with crisp `z`-separation |
| **PiP Inset Cards** | Rounded-rect floating cards (`~35–45%` width, top-center/top-left, `2–3 px` dark stroke) (`video4` f007–009, f030–032, f093–095) | Not used; uses split multi-floor framing instead | Render 2D PiP cards in HyperFrames overlay or `NOINK` HUD layer above `y = 32%` |
| **Aerial Haze / Fog** | Light muted storm haze in `video1` (`#958a79` / `#6d7477`); clean distant hills in `video2–4` | Minimal indoor fog; depth carried by warm/cool room lighting contrast | Soft horizon fog starting past `35–60 m` (`video1` storm `25->220 m`, suburban `45->320 m`) |
| **Bloom / Glow** | Emissive-only: `video2` UFO beam & sun, `video3` f060 golden hand burst, `video4` f019–024 heat lamp | Cool monitor glow (`video5` f006–020, f056–060) & doorway warm spill | `Bloom` threshold `1.0`, intensity `0.45–0.55`, radius `0.6`; never bloom white captions or skin |

## 2. Vertical Framing Zones (`9:16` Safe Layout)
- **Top `5%–16%`:** Speed badges (`>>` / `<<`), hero title callouts (`STORM CHASER`, `EF5`), or PiP inset diagram cards (`video4`).
- **Middle `18%–62%`:** Primary 3D subject, cutaway interior, or X-ray zone (`video1` engine, `video5` upper/lower split).
- **Caption Band (Measured):**
  - **Style A:** `67.0%–69.8%` from top (**`30.2%–33.0%` from bottom**, center **`31.5%` from bottom**).
  - **Style B:** `58.6%–60.8%` from top (**`39.2%–41.4%` from bottom**, center **`40.3%` from bottom**).
- **Bottom `0%–26%`:** Ground foreground, soil cutaway (`video1` f077–084, `video3`, `video5`), or road/grass lead-in.

## 3. Post-Processing Order (`Bridge.tsx`)
`ink` (Style A only) -> `lens pre` -> `lens main` -> `bloom (thr 1.0)` -> `NEUTRAL tone map` -> `grade` (MSAA 4, **film grain OFF**).
