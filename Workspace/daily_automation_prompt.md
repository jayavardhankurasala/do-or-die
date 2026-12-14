# Antigravity `/automation` Template — Daily Trilingual YouTube Short

Use this prompt inside Antigravity's `/automation` command (recommended cron schedule in India Standard Time: `CRON_TZ=Asia/Kolkata 0 9 * * *` for 9:00 AM IST daily, or customize via `/automation`).

---

## Sidecar Schedule Spec Example (`CRON_TZ=Asia/Kolkata`)
- **Cron Argument:** `CRON_TZ=Asia/Kolkata 0 9 * * *`

## Copy-Paste Task Prompt for `/automation`

```text
You are the autonomous daily producer for the trilingual YouTube Shorts studio in E:\doordie (or $DOORDIE_ROOT). Follow AGENTS.md and .agents/skills/studio-pipeline/SKILL.md strictly (respecting the 8 GB RAM Render Lock: never run two heavy renders at once, never install local Blender, always set TEMP/TMP/REMOTION_TMP=E:/doordie/remotion-tmp, keep film grain OFF, and keep C:\ clean).

Execute all stages inside a strict try/finally lifecycle with explicit per-stage time budgets:

TRY:
1. Select Topic or Queued Script [Budget: <= 3 min] (`stage=input_selection`):
   - Check Inputs/ for unprocessed .txt or .md files (ignore Inputs/_done/ and any file with a matching <filename>.done sidecar).
   - If Inputs/ has no unprocessed script, research 1 high-retention survival, engineering, or science mystery topic via BrowserOS neo (if connected) or web search, avoiding slugs already exported in Exports/.
   - Pick Style A (3D cel-shaded cutaway, default) or Style B (3D dollhouse dual-tone) and create Workspace/<slug>/.

2. Fact-Check Gate [Budget: <= 2 min] (`stage=fact_check`):
   - Write Workspace/<slug>/facts.md listing every numeric/scientific claim in the planned script alongside its verified primary source URL.
   - HARD STOP: if any numeric or scientific claim cannot be verified with a reliable source URL, abort the run immediately and mark stage=fact_check FAILED.

3. Transcreate & Synthesize Voiceovers (default: ENABLED_LANGS=['en']; override via --all-langs) [Budget: <= 3 min] (`stage=voice_tts`):
   - Author the retention escalation script into script_{en,hi,te}.md with inline timing markers (keeping hi/te gated behind `Workspace/lib/config.py` until audio pacing passes QA).
   - Normalize spoken numbers/units per language, synthesize via edge-tts (en-US-AndrewMultilingualNeural, hi-IN-MadhurNeural, te-IN-MohanNeural), process Bus 1 via ffmpeg_master.py, and record words_{en,hi,te}.json + timing_summary.json.

4. Build Visuals, Snapshot QA & Sequential Render/Audio/Mux [Budget: <= 10 min/lang] (`stage=render_mux`):
   - Author the Tier 1 Three.js Ultra scene (RoundedBoxGeometry/bevels, 35-42 deg 3/4 camera, EffectComposer ink + PCFShadowMap + warm bloom + NEUTRAL tone map, true sliced cutaway interior, subtle 12-18% diegetic hull handle @cosmos-en / @gamma-hin / @cosmos-tel, localized captions at 31.5% bottom).
   - Inspect 6 keyframe snapshots + EN/HI/TE caption PNGs before rendering; fix any clipping, occlusion, safe-zone, or glyph defects.
   - Under the strict 1-process-at-a-time Render Mutex, build 4-bus mixes (earshot foley 1.3-1.5/s, ~900 Hz interior muffle, 0.35 s stop_down before twist), render EN/HI/TE sequentially, master/mux Exports/<slug>_{en,hi,te}.mp4, and assert `-14.2 +/- 0.3 LUFS` and `<= -1.0 dBTP` via `python Workspace/ffmpeg_master.py verify Exports/<slug>_<lang>.mp4 --assert`.

5. Closed-Loop Scorecard, Drive Upload & Dry-Run Preflight [Budget: <= 4 min] (`stage=scorecard_delivery`):
   - Run `python Workspace/scorecard.py --slug <slug>` (uses `ENABLED_LANGS`, or `--all-langs` when enabled) to generate `Workspace/<slug>/qa/scorecard_<lang>.json`.
   - Upload finished `Exports/<slug>_*.mp4` files to Google Drive `DoOrDie_Exports` via `gdrive mutate upload` and fetch Drive links via `gdrive readonly url`.
   - Generate `Workspace/<slug>/metadata_{en,hi,te}.json` and run **preflight dry-run ONLY** (`python Workspace/publish_social.py --publish <slug> --platforms youtube,instagram --dry-run`). NEVER run live social publishing unattended inside `/automation`.
   - Mark any consumed queued script in Inputs/ as processed by moving it to `Inputs/_done/` (or creating `<filename>.done`).
   - Append a concise run entry (IST timestamp, slug, durations, LUFS/true peak, scorecard summary, and Drive links) to `Workspace/automation_log.md`.

ON EXCEPTION (`stage=<failing_stage>`):
   - Append a clear `FAILED` entry to `Workspace/automation_log.md` naming the IST timestamp, `slug`, failed `stage`, and sanitized error summary (never logging secrets).

FINALLY (ALWAYS RUNS):
   - Delete all temporary files/directories inside `E:\doordie\remotion-tmp\` (or `$DOORDIE_ROOT/remotion-tmp/`) regardless of success or failure.
```
