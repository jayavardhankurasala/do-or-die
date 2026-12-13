# DoOrDie Studio — Automation & Delivery Log

## Run: `mariana_bedroom` (`2026-12-13 18:13 IST`)
- **Mode:** `/swarm` (`@script-i18n`, `@scene-3d`, `@audio-mix`, `@verifier` + Coordinator Render Mutex)
- **Visual Spec:** Style A Tier 1 Three.js Ultra (`RoundedBoxGeometry` + `EffectComposer` `NeutralToneMapping`, grain OFF) + HyperFrames (`1080x1920`, `30 fps`, CRF 16)
- **Audio Spec:** 4-bus mix (`earshot` 55 raw stems @ `1.393–1.396 hits/s`, `~900 Hz` interior muffle, `0.35 s` pre-twist `stop_down`) via `ffmpeg_master.py`
- **Google Drive Folder (`DoOrDie_Exports`):** https://drive.google.com/drive/folders/1x6Z36r-OxtY3tYMeRByOQvudFSfVOIbL

| Lang | Local Export | Duration | Size | Loudness / Peak | Peak Render RAM | Render Time | Google Drive Link |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `en` | `E:\doordie\Exports\mariana_bedroom_en.mp4` | `48.733 s` | `29.9 MB` (`31,356,789` B) | `-14.3 LUFS` / `-1.2 dBTP` (`LRA 2.5 LU`) | `1869.7 MB` | `4m 55.9s` | https://drive.google.com/file/d/1W4MXlWn87Wcs8EYalkJmIme67OdJjSea/view?usp=drivesdk |
| `hi` | `E:\doordie\Exports\mariana_bedroom_hi.mp4` | `64.464 s` | `38.4 MB` (`40,214,597` B) | `-14.2 LUFS` / `-1.3 dBTP` (`LRA 3.1 LU`) | `1907.4 MB` | `6m 25.8s` | https://drive.google.com/file/d/1zycDlRw3s8ef_Z6KFlkcXchiZqBPBNEa/view?usp=drivesdk |
| `te` | `E:\doordie\Exports\mariana_bedroom_te.mp4` | `58.864 s` | `35.7 MB` (`37,423,185` B) | `-14.2 LUFS` / `-1.1 dBTP` (`LRA 2.7 LU`) | `2038.8 MB` | `5m 58.0s` | https://drive.google.com/file/d/1BN3o-lm9y49bNQwoYorhu16zSNDNJcKp/view?usp=drivesdk |

### Snapshot QA Fixes Applied Prior to Final Render
- Aligned `build_hf.py` `load_timing_for_lang()` to read `voice/timing_summary.json` list-based beats & exact cue timestamps (`0–2 f` audio lock).
- Shifted top HUD callouts to clear Shorts top safe zone (`0` layout/runtime/contrast errors across `en`, `hi`, `te`).
- Raised Beat 3 camera `lookY` (`1.92`) so `CLOSED-LOOP LIFE SUPPORT` cleared the character's head/headphones.
- Adjusted Beat 5 anglerfish path (`az=3.25`, `scale=0.82`) outside the riveted titanium cutaway rim, and moved Beat 6 dome bonk + `THUD!` to the right rim so `#phone-popup` and character expression stayed unobstructed.
- Verified `E:\doordie\remotion-tmp` cleaned (`0` items).
