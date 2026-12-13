# Outlines & Ink Grammar (Calibrated to 5 Reference Videos)

Measured across `459` frames (`Workspace/refs_metrics.json`) using a local-contrast dark-edge ink detector (`Y' < 0.22` and `3x3_max(Y') - Y' > 0.14`).

## 1. Measured Dark-Edge Ink Share

| Video | Style | Ink Pixel Share (`%`) | Visual Role |
| :--- | :--- | :--- | :--- |
| `video1` | Style A (Storm Chaser) | `2.49%` | Crisp near-black cel outlines on vehicle panels, tires, hay bales, engine parts, earth roots & anchor spikes |
| `video2` | Style A (Backyard Alien) | `4.81%` | Prominent comic/cel black ink lines on fence slats, house trim, trees, characters & UFO |
| `video3` | Style A (Humanville) | `3.28%` | Crisp black outlines on miniature houses, crowd, boxes, trade stall & alien hand |
| `video4` | Style A (Pet Anaconda) | `1.84%` | Clean thin black ink on terrarium frame, furniture, snake scales, pond stones & PiP borders |
| `video5` | Style B (Dollhouse) | `1.49%` | **No heavy world ink pass** (dark share comes mainly from caption strokes and recessed shadow edges) |

## 2. Style A vs Style B Outline Rules
1. **Primary Style A (`ink.ts` ON):**
   - **Color:** Near-black `#0b0a0c` / `#08080a` (never tinted grey on foreground hero objects).
   - **Width:** Constant screen-space `~2.5–3.5 px` at `1080x1920` (`~2 px` at `720p`) on silhouettes, depth jumps, and convex creases (`video1` armor plates, `video2` fence/house corners, `video4` tank glass edges).
   - **X-Ray Exception:** When outer armor/chassis becomes translucent (`video1` `f02566–f03112`), cross-fade the outer shell's fill AND ink opacity over `5 f` (`83 ms` @60fps) to `~0.25–0.35`, keeping full-strength ink on the internal engine & hoses, and dissolve back to opaque over `10 f` (`167 ms`).
   - **No Motion-Blur Smear:** Even during `7–15 f` whip-pans (`video2`, `video4`) and `3–7 f` window/roof fly-throughs (`video1`), ink contours stay sharp and crisp—never smeared with artificial directional blur.
   - **`NOINK` Layer:** Keep 2D character billboards, caption text, `>>` badges, PiP inset cards, and UI callouts on `NOINK` so the post-process world ink pass never double-outlines them.
   - **Pass Order:** `ink -> lens pre -> lens main -> bloom -> NEUTRAL tone map -> grade` so distant DOF blurs world ink naturally rather than drawing razor lines over blurry backgrounds.
2. **Secondary Style B (`ink.ts` OFF or Crease-Minimal):**
   - Rely on crisp 3D geometry silhouettes, material color contrast, and dual-tone lighting instead of world ink lines (`video5`), keeping bold black strokes strictly on HyperFrames captions (`ALL-CAPS`).
