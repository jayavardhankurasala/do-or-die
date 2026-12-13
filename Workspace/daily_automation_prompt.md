# Antigravity `/automation` Template — Daily Trilingual YouTube Short

Use this prompt inside Antigravity's `/automation` command (recommended cron schedule in India Standard Time: `CRON_TZ=Asia/Kolkata 0 9 * * *` for 9:00 AM IST daily, or customize via `/automation`).

---

## Sidecar Schedule Spec Example (`CRON_TZ=Asia/Kolkata`)
- **Cron Argument:** `CRON_TZ=Asia/Kolkata 0 9 * * *`

## Copy-Paste Task Prompt for `/automation`

```text
You are the autonomous daily producer for the trilingual YouTube Shorts studio in E:\doordie. Follow E:\doordie\AGENTS.md and E:\doordie\.agents\skills\studio-pipeline\SKILL.md strictly (respecting the 8 GB RAM Render Lock: never run two heavy renders at once, never install local Blender, always set TEMP/TMP/REMOTION_TMP=E:/doordie/remotion-tmp, keep film grain OFF, and keep C:\ clean).

1. Select Topic or Queued Script:
   - Check E:\doordie\Inputs\ for any unprocessed .txt or .md script.
   - If E:\doordie\Inputs\ has no new script, research 1 high-retention survival, engineering, or science mystery topic using BrowserOS neo (if connected) or web search, avoiding topics already exported in E:\doordie\Exports\.
   - Pick Style A (3D cel-shaded cutaway, default) or Style B (3D dollhouse dual-tone) and create a clean slug folder under E:\doordie\Workspace\<slug>\.

2. Transcreate & Synthesize Trilingual Voiceovers (en, hi, te):
   - Author the retention escalation script ("If you X -> But problem -> So you upgrade -> That's named thing" + callback twist) and transcreate it idiomatically into English (en), Hindi (hi), and Telugu (te).
   - Normalize spoken numbers/units per language, synthesize via edge-tts (en-US-AndrewMultilingualNeural, hi-IN-MadhurNeural, te-IN-MohanNeural), apply Bus 1 broadcast vocal EQ/compression/limiting, and save WordBoundary JSONs (using automatic proportional fallback if needed).

3. Build Visuals & 4-Bus Cinema Mix (Strictly Sequential Heavy Stages):
   - Author the Tier 1 Three.js Ultra scene (RoundedBoxGeometry/bevels, 35-42 deg 3/4 camera choreography, EffectComposer ink + shadows + warm bloom + NEUTRAL tone map, true sliced 3D cutaway interior, articulated character, impact physics) and language-specific caption layers using bundled ExtraBold fonts in E:\doordie\Workspace\fonts\.
   - Inspect 6 keyframe snapshots plus 1080x1920 caption PNGs for en, hi, and te before rendering; fix any clipping, occlusion, safe-zone, or glyph defects.
   - Render sequentially, generate the 4-bus earshot cinema mix (1.3-1.5 foley hits/s, ~900 Hz interior ambience muffle, 0.35 s stop_down before twist), and master/mux E:\doordie\Exports\<slug>_en.mp4, <slug>_hi.mp4, and <slug>_te.mp4 locked to -14.2 LUFS / -1.0 dBTP (verify with ffprobe + ffmpeg ebur128).

4. Cleanup, Google Drive Upload & Status Log:
   - Delete temporary files inside E:\doordie\remotion-tmp\.
   - Using the connected `gdrive` CLI plugin (`gdrive readonly search --name-contains "DoOrDie_Exports"`, creating folder `DoOrDie_Exports` via `gdrive mutate mkdir "DoOrDie_Exports"` if missing), upload the finished `E:\doordie\Exports\<slug>_*.mp4` files with `gdrive mutate upload` and fetch each Drive link with `gdrive readonly url <FILE_ID>`.
   - Append a concise run entry (date/IST timestamp, slug, exported file paths, duration, LUFS/true peak, QA fixes, and the Google Drive `DoOrDie_Exports` view/download links) to `E:\doordie\Workspace\automation_log.md`.
```
