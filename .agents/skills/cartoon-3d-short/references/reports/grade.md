# Color Grade & Audio Master Targets (Calibrated to 5 Reference Videos)

Measured from `459` extracted frames + full audio tracks across `video1.mp4`–`video5.mp4` (`Workspace/refs_metrics.json`).

## 1. Measured Frame Luma, Saturation & Caption Geometry

| Video | Style | `Y' p5` | `non-ink Y' p5` | `Y' p25` | `Y' p50` (Median) | `Y' p75` | `Y' p95` (Highlight) | `Y' mean` / `std` | `Sat mean` / `p50` / `p90` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `video1` | Style A (Storm) | `0.186` | `0.204` | `0.329` | `0.498` | `0.595` | `0.679` | `0.463` / `0.165` | `0.255` / `0.178` / `0.478` |
| `video2` | Style A (Suburban) | `0.157` | `0.231` | `0.368` | `0.497` | `0.572` | `0.860` | `0.494` / `0.193` | `0.418` / `0.440` / `0.603` |
| `video3` | Style A (Terrarium) | `0.184` | `0.200` | `0.302` | `0.448` | `0.572` | `0.672` | `0.439` / `0.163` | `0.317` / `0.293` / `0.503` |
| `video4` | Style A (Habitat) | `0.241` | `0.271` | `0.382` | `0.484` | `0.622` | `0.745` | `0.504` / `0.162` | `0.286` / `0.247` / `0.468` |
| `video5` | Style B (Dollhouse) | `0.159` | `0.160` | `0.232` | `0.317` | `0.445` | `0.650` | `0.353` / `0.160` | `0.387` / `0.362` / `0.679` |

## 2. Measured Audio Loudness & SFX/Onset Density

| Video | Integrated LUFS | LRA (`LU`) | True Peak (`dBTP`) | Audio Onsets (`total` / `per s`) | Strong SFX Transients (`total` / `per s`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `video1` | `-14.2` | `1.9` | `-0.7` | `188` (`2.13/s`) | `114` (`1.29/s`) |
| `video2` | `-14.3` | `3.9` | `-0.2` | `236` (`2.23/s`) | `133` (`1.26/s`) |
| `video3` | `-14.1` | `3.2` | `-0.7` | `209` (`2.24/s`) | `121` (`1.29/s`) |
| `video4` | `-14.3` | `3.0` | `-0.6` | `210` (`2.03/s`) | `132` (`1.28/s`) |
| `video5` | `-14.1` | `2.0` | `-3.0` | `143` (`2.34/s`) | `89` (`1.46/s`) |

## 3. Target Calibration Values (`grade.ts` + FFmpeg Grade + `earshot` Master)
- **Style A Visual Grade Target:**
  - `Y' p50` = **`0.45–0.50`**, `non-ink Y' p5` = **`0.20–0.27`** (lifted colored shadows, never crushed below `0.15`), `Y' p95` = **`0.67–0.86`**.
  - `Sat p50` = **`0.18–0.44`**, `Sat p90` = **`0.47–0.60`** (use `0.25–0.32` mean for grounded storm/habitat tones, `~0.42` for bright suburban/cartoon beats).
- **Style B Visual Grade Target:**
  - `Y' p50` = **`0.31–0.34`**, `Y' p5` = **`0.16`**, `Y' p95` = **`0.65`**, with high accent `Sat p90` = **`0.65–0.68`** for cool LED/screen spill against warm tungsten/soil.
- **Unified FFmpeg Grade Pass (Three.js + HyperFrames Parity):**
  - Match `bt709` full-to-TV color tagging (`-colorspace bt709 -color_primaries bt709 -color_trc bt709`), lift blacks gently above `Y' 0.16` (`eq` / `curves`), keep **film grain OFF**, and apply subtle `-5%` edge vignette only if scenes read flat.
- **Audio Master Target (`earshot`):**
  - Integrated **`-14.0 LUFS`** (refs `-14.1` to `-14.3`), ceiling **`-1.0 dBTP`**, compressed `LRA 1.9–3.9 LU`, with **`~1.3` strong SFX cues/s** (`1.26–1.46/s`, `2.03–2.34` onsets/s) locked **`0–50 ms` (`0–2 frames`)** after visual triggers/prop snaps and `0.3–0.5 s` music stop-downs before reveals.
