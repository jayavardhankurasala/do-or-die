# Look-Match Study: Calibrated Context (5 Local Reference Videos)

## Reference Corpus
All measurements come from 100%-coverage extraction (`Workspace/extract_all_refs.py`, `Workspace/refs_metrics.json`) across `E:\doordie\References\video1.mp4`–`video5.mp4`:
- `459` extracted frames (`1 Hz` + `gt(scene,0.25)` deduplicated at `0.25s`) in `references/frames/<video_slug>/`.
- `26` ordered `5x4` contact sheets (`references/sheets/<video_slug>_sheet_01..NN.jpg`), all `26` inspected sequentially.
- Primary **Style A** (`video1`–`video4`): 3D cel-shaded cutaway with crisp black ink outlines, X-ray overlays, PiP inset cards, `>>` speed badges, yellow/orange callouts, and `31.5%`-from-bottom captions.
- Secondary **Style B** (`video5`): 3D dollhouse dual-tone cutaway (warm upper house vs cool violet/blue underground room, ALL-CAPS `40.3%`-from-bottom captions).
- Original Bridge study files are preserved in `references_original_backup/`.

## Topic Reports (`references/reports/`)
Every topic report (`motion.md`, `depth.md`, `textures.md`, `characters.md`, `lighting.md`, `outlines.md`, `grade.md`) is calibrated to our 5 local reference videos and maps directly onto our Three.js + Remotion (`cartoon-3d-short`) and HyperFrames (`2D` overlays/captions/cards) stack.
