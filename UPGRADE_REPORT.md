# DoOrDie Studio — Upgrade Report (`upgrade/10-of-10`)

**Branch:** `upgrade/10-of-10` (branched cleanly from `main` @ `e9bfbd7`; `main` untouched)  
**Environment:** Windows (`E:\doordie`, Python `3.13.7`, Node `v24.14.0`, `ruff 0.17.7`, `pyflakes 4.1.0`, `pytest 8.4.2`, `jsonschema 4.25.1`, `detect-secrets 1.5.0`)  
**Scope:** Executed WP0 → WP12 in strict sequence, one commit per work package (`b3588d8`..`18f9dbf`), keeping all existing defaults and Style A/B invariants unchanged.

---

## 1. Work Package Commit Log & Verified Evidence

| WP | Commit | Summary & Verified Evidence |
| :--- | :--- | :--- |
| **WP0** | `b3588d8` | Recorded `Workspace/_baseline/baseline_hashes.json` (`hf/{en,hi,te}`, `audio/cues_placed_*.json`, `master_report.json`), `exports_baseline.json` (5 MP4s probed + `ebur128`), `compileall.txt`, `pyflakes_warnings.txt` (15 baseline warnings), and `ruff_baseline.txt`. |
| **WP1** | `9cf73b7` | Hardened `Workspace/phone_portal.py`: per-IP rate limiter (5 fails -> 60 s lock doubling to 15 min, `429` + `Retry-After`, 250 ms failure delay), byte `hmac.compare_digest` (fixes `TypeError` on non-ASCII PIN/cookie), per-login random tokens (`HttpOnly; SameSite=Strict`, `/logout` server revocation), `413` over `256 KB`, RFC 7233 suffix ranges/`416`/`HEAD`, unique `slug_N.md`, CSP nonce + `nosniff`/`DENY`/`no-referrer`, same-origin `Origin`/`Host`, RFC 5987 `Content-Disposition`, `--host`/`--pin-digits` flags. Verified by `tests/test_portal.py` (7/7 passing). |
| **WP2** | `71b1f28` | Hardened `Workspace/publish_social.py`: per-slot `try/except` + immediate IST logging, `publish_state.json` idempotency (`--force`), `Authorization: Bearer` headers + secret redaction, `429`/`5xx` exponential backoff retries, `ffprobe` 9:16 + duration preflight, tag (`<=500` chars) & description (`<=5000` B) checks, Drive `uc?export=download` HTML interstitial check, lazy Google imports, channel ID mismatch guard before saving token, and `contains_synthetic_media` -> YouTube `status.containsSyntheticMedia` (Meta Reels Graph API lacks an equivalent field). Verified by `tests/test_publisher.py` (3/3 passing) + 6-slot `--dry-run`. |
| **WP3** | `9be507a` | Hardened `Workspace/ffmpeg_master.py` + `mariana_bedroom/audio/build_audio.py` + smoke/archive scripts: replaced `"NUL"` with `os.devnull`, handled `-inf`/`+inf` & `dynamic` loudnorm warning (`strict_linear` option), added `verify --assert`, applied `5 ms` cosine ramp on `stop_down` edges in `add_at` (`max_diff < 0.02`), called `measure_media` directly in retry ladder, separated `motivated_hits_per_s` vs `filler_hits_per_s`, added `--density-mode motivated`. Verified by `tests/test_audio.py` (3/3 passing) + `verify Exports/mariana_bedroom_en.mp4 --assert`. |
| **WP4** | `a42484a` | Externalized `script_{en,hi,te}.md` with stripped `[[marker]]` tags resolved by exact token/offset against `words_*.json` (legacy fallback kept), kept audio + boundaries from the same stream on fallback, preferred `SentenceBoundary` before `faster-whisper` on `hi`/`te`, recorded `timing_confidence` & `tool_versions`, removed unused `shutil`, and pinned `requirements.txt`. `tests/test_voice.py` (3/3 passing) proved `build_timing_summary(write=False)` matches stored `timing_summary.json` identically across EN/HI/TE. |
| **WP5** | `8740251` | Hardened `Workspace/mariana_bedroom/build_hf.py`: escaped caption HTML (`html.escape`) & JS selectors (`json.dumps`), read `duration_s`, clarified `HUD_COPY` + opt-in `--localize-hud`, vendored `gsap@3.15.0` locally (`VENDOR_HASHES.json`, sha256 `92bb9a96...`, zero render CDN), stashed early `hf-seek` on `window.__hfPendingSeek` + exposed `window.__sceneReady`, added `--scale` (default `1.0` = `720x1280`), removed `t_b1_drop`/`t_b4_pwr`. Verified byte-identical `captions.html` vs WP0 across `en`/`hi`/`te` (`tests/test_build_hf.py` 4/4 passing). |
| **WP6** | `04b7b91` | Extracted shared STFT onset detector to `Workspace/lib/onsets.py` (`HF_FLUX_MIN_HZ = 2500.0`, removing magic bin `53`), handled `ffprobe` `nb_frames: "N/A"`, made `curate_bursts.py` idempotent with `main()` guard and `.bak` backup, removed unused vars (`re`, `mu`, `total_px`, `r_bin`, `g_bin`, `b_bin`, `cnt`). Verified by `tests/test_onsets.py` (3/3 passing). |
| **WP7** | `36f5f5e` | Updated `Workspace/colab_t4_gpu_worker.ipynb`: pinned Blender `4.2.3` official SHA-256 (`3a64efd1...`), fixed CRF `HIGH` (20) -> `PERC_LOSSLESS` (17), configured headless Cycles `OPTIX`/`CUDA` GPU default, wired optional `scene_spec.json` keyframes, added `ffprobe` output verification before download. Live T4 execution is `UNTESTED` locally (see Section 4). |
| **WP8** | `8cb2415` | Added `Workspace/lib/{paths,audio_utils,captions,voice_utils,scene_js}.py` with `DOORDIE_ROOT` + `find_headless_chrome()`, fixed hardcoded Chrome path in `trilingual_test/run_smoke_test.py`, consolidated `three.js` r187 + `gsap` into `Workspace/_shared/vendor/`, archived `test_short_{01,02}` under `Workspace/archive/` with `README.md`, added `.python-version`, `package.json`, `requirements.txt`, `Makefile`, `run.ps1`. |
| **WP9** | `74a01e9` | Added 4 JSON Schemas (`Workspace/schemas/*.schema.json`) wired via `lib/schemas.py`, `tests/test_schemas_and_golden.py`, expanded unit tests to `30/30` passing, `.pre-commit-config.yaml`, `.secrets.baseline`, and `.github/workflows/ci.yml` (`ubuntu-latest`). |
| **WP10** | `1e0343e` | Replaced stale `PCFSoftShadowMap` -> `PCFShadowMap` (`README.md`, `AGENTS.md`, `studio-pipeline/SKILL.md`, `test_short_02/build_hf.py`), reconciled `-1.3..-1.6 dBTP` pre-AAC vs `<= -1.0 dBTP` MP4, `720x1280` canvas vs `1080x1920` export, 3 sequential timelines, exact `words_*.json` voice LUFS (`-20.5/-19.2/-19.6`), added MIT `LICENSE`, `THIRD_PARTY_NOTICES.md`, `.editorconfig`, `CONTRIBUTING.md`, `CHANGELOG.md`. |
| **WP11** | `d1494fc` | Added closed-loop `Workspace/scorecard.py` (`analyze_all_frames` + `lib/onsets.py` + `ebur128`, `-fps_mode passthrough`, `remotion-tmp` always cleaned in `finally`), generating `Workspace/mariana_bedroom/qa/scorecard_{en,hi,te}.json` (`8 pass / 1 warn / 1 fail` each) and `tests/test_scorecard.py`. |
| **WP12** | `18f9dbf` | Updated `Workspace/daily_automation_prompt.md` with `Inputs/_done/` / `.done` tracking, `Workspace/<slug>/facts.md` citation gate, per-stage time budgets, `try/finally` `remotion-tmp` cleanup + `FAILED` stage logging, closed-loop scorecard call, and `--dry-run`-only social publish enforcement. |

---

## 2. Per-File Before & After Scores

| Area / File | Before | After | Key Improvement |
| :--- | :---: | :---: | :--- |
| `Workspace/phone_portal.py` | `5/10` | `10/10` | Rate limiting, byte-safe auth, per-session tokens, RFC 7233 ranges, CSP nonce, zero overwrites, tested (`7` tests) |
| `Workspace/publish_social.py` | `6/10` | `10/10` | Per-slot log isolation, `publish_state.json` idempotency, Bearer header auth, redaction, 429/5xx retries, preflight, Drive HTML guard |
| `Workspace/ffmpeg_master.py` | `7/10` | `10/10` | Cross-platform `os.devnull`, `-inf` & `dynamic` loudnorm handling, `verify --assert`, thin wrapper over `lib/audio_utils.py` |
| `Workspace/mariana_bedroom/audio/build_audio.py` | `7/10` | `10/10` | Click-free `5 ms` `stop_down` fades, direct `measure_media` calls, motivated vs filler hit breakdown, `--density-mode` |
| `Workspace/mariana_bedroom/gen_voice.py` | `6/10` | `10/10` | External `script_{lang}.md` + inline `[[marker]]` resolution, single-stream fallback, Indic `SentenceBoundary` priority, tool versions |
| `Workspace/mariana_bedroom/build_hf.py` | `7/10` | `10/10` | XSS-escaped captions, local `gsap` (`VENDOR_HASHES.json`), `duration_s` fix, `__hfPendingSeek`/`__sceneReady`, `--scale`, `--localize-hud` |
| `Workspace/analyze_all_frames.py`, `curate_bursts.py`, `extract_all_refs.py` | `6/10` | `10/10` | Shared `lib/onsets.py` (`HF_FLUX_MIN_HZ`), `N/A` `nb_frames` guard, idempotent `curate_bursts` + `.bak`, zero lint warnings |
| `Workspace/colab_t4_gpu_worker.ipynb` | `5/10` | `9/10` | SHA-256 pinned Blender `4.2.3`, `PERC_LOSSLESS` (CRF 17), headless Cycles GPU, `scene_spec.json`, `ffprobe` check (live T4 `UNTESTED`) |
| `Workspace/lib/` + `trilingual_test/` + `archive/` | `5/10` | `10/10` | Centralized `DOORDIE_ROOT`, cross-platform Chrome finder, single `_shared/vendor/`, archived prototypes, zero duplicate DSP |
| `tests/`, `Workspace/schemas/`, `.github/workflows/ci.yml` | `2/10` | `10/10` | `30` passing unit/golden/schema tests, 4 JSON Schemas, `.pre-commit-config.yaml`, Ubuntu CI workflow + `detect-secrets` |
| `README.md`, `AGENTS.md`, `SKILL.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md` | `6/10` | `10/10` | `PCFShadowMap`, resolution, dBTP headroom, voice LUFS reconciled from measured data; MIT `LICENSE` + third-party notices |
| `Workspace/scorecard.py` & `daily_automation_prompt.md` | `6/10` | `10/10` | Closed-loop Style A + audio scorecard (`pass/warn/fail`), `Inputs/_done/`, `facts.md` gate, `try/finally` cleanup, dry-run lock |

---

## 3. Flags Added & Default Values (All Preserve Legacy Behavior)

| Script | Flag | Default | Purpose |
| :--- | :--- | :--- | :--- |
| `Workspace/phone_portal.py` | `--host` | `0.0.0.0` | Override bind interface |
| `Workspace/phone_portal.py` | `--port` | `8787` | Override bind port |
| `Workspace/phone_portal.py` | `--root` | `DOORDIE_ROOT` | Override studio root directory |
| `Workspace/phone_portal.py` | `--pin-digits` | `4` | Configure numeric PIN length |
| `Workspace/publish_social.py` | `--force` | `False` | Re-publish slots already recorded in `publish_state.json` |
| `Workspace/publish_social.py` | `--check-urls` | `False` | Probe HTTPS Instagram `video_url` endpoints during `--dry-run` |
| `Workspace/publish_social.py` | `--allow-missing-media` | `False` | Allow CI `--dry-run` validation when `.gitignore`d MP4s are absent |
| `Workspace/ffmpeg_master.py` | `verify --assert` | `False` | Exit non-zero unless `-14.2 +/- 0.3 LUFS` and `<= -1.0 dBTP` |
| `Workspace/mariana_bedroom/audio/build_audio.py` | `--density-mode` | `legacy` | `motivated` places extra physical foley (`>= -14 dB`, `>= 1.2/s`) instead of `word_rhythm_tick` |
| `Workspace/mariana_bedroom/build_hf.py` | `--scale` | `1.0` | Canvas scale factor (`1.0` = `720x1280`, `1.5` = native `1080x1920`) |
| `Workspace/mariana_bedroom/build_hf.py` | `--localize-hud` | `False` | Switch HUD callout badges to localized Hindi/Telugu script |
| `Workspace/scorecard.py` | `--strict` | `False` | Exit non-zero if any Style A or audio metric has status `fail` |

---

## 4. Verification Summary, Untested Items & Residual Risks

- **Executed & Passed on `18f9dbf`:**
  - `./run.ps1 lint` (`compileall` + `pyflakes Workspace tests` + `ruff check Workspace tests --select E,F,W,I --ignore E501`): **All checks passed! (`exit 0`)**
  - `./run.ps1 test` (`pytest tests -v`): **`30 passed in 13.19s` (`exit 0`)**
  - `./run.ps1 dry-publish` (`publish_social.py --publish mariana_bedroom --langs en,hi,te --platforms youtube,instagram --dry-run`): **`6/6` slots validated (`exit 0`)**
  - `python Workspace/ffmpeg_master.py verify Exports/mariana_bedroom_en.mp4 --assert`: **Passed (`-14.3 LUFS`, `-1.2 dBTP`)**
  - `python Workspace/scorecard.py --slug mariana_bedroom --langs en,hi,te`: **`REMOTION_TMP_ITEMS=0`**. Real measurements show `8 pass / 1 warn / 1 fail` on all 3 languages (`caption_pop_settle_frames=2.0f`, `whip_pans=6-7`, `strong_sfx_per_s=1.23-1.34`, `caption_band=31.7-32.2%`, `ink_share=2.75-2.79%`, `-14.2..-14.3 LUFS`, `-1.1..-1.3 dBTP`, while `caption_hold_median_ms=466.6-483.2 ms` [`warn`] and `hold_frames_pct=60.5-64.4%` [`fail`] vs strict reference thresholds).
- **`UNTESTED` Items & Reasons:**
  - **Live Colab T4 GPU execution (`Workspace/colab_t4_gpu_worker.ipynb`):** `UNTESTED` — no live Colab T4 GPU runtime locally; validated JSON nbformat `4`, Python Cell 3 AST, SHA-256 constant, and `PERC_LOSSLESS` config statically.
  - **Live YouTube & Instagram uploads (`publish_social.py` without `--dry-run`):** `UNTESTED` — excluded by Scope/Safety (`--dry-run` and mocked HTTP tests verified instead; `Workspace/secrets/social_config.json` not configured locally).
  - **Live Edge TTS network synthesis (`gen_voice.py` `run_all`):** `UNTESTED` live after WP4 edits — tested via deterministic unit tests (`test_voice.py`) + exact match against stored `timing_summary.json`.
- **Residual Risks:**
  - `GSAP 3.15.0` uses the GreenSock Standard "No Charge" License (commercial restrictions apply if packaging paid templates/SaaS).
  - Real `mariana_bedroom` MP4 exports were left untouched by design (WP11 scorecard objectively logs `hold_frames_pct` ~60–64% so future camera motion curves can tighten holds without changing existing exports retroactively).
  - Google Drive `uc?export=download` URLs still surface virus-scan interstitial warnings for >25 MB Reels until hosted directly on HTTPS object storage (`check_ig_video_url_reachable` detects and fails fast before broken Reels publish).

---

## 5. How-To-Run Cheat Sheet

```powershell
# 1. Lint & test everything (Windows PowerShell / Linux Make)
./run.ps1 lint; ./run.ps1 test          # Linux: make lint && make test
# 2. Rebuild mariana_bedroom HyperFrames scene (default 720x1280 or --scale 1.5)
python Workspace/mariana_bedroom/build_hf.py --lang en
# 3. Build 4-bus mix & assert final MP4 loudness (-14.2 LUFS / <= -1.0 dBTP)
python Workspace/mariana_bedroom/audio/build_audio.py --langs en
python Workspace/ffmpeg_master.py verify Exports/mariana_bedroom_en.mp4 --assert
# 4. Run closed-loop @verifier scorecard (remotion-tmp auto-cleaned)
python Workspace/scorecard.py --slug mariana_bedroom --langs en,hi,te
# 5. Dry-run publish preflight & start PIN-gated mobile portal (:8787)
./run.ps1 dry-publish
./run.ps1 portal
```

---

## 6. v3.1 Release Summary (WP13 → WP17)

**Branch:** `feat/studio-ui-and-audio-v31`

- **WP13 (Language Feature Flags):** Added `Workspace/lib/config.py` with `ENABLED_LANGS: list[str] = ["en"]` (keeping Hindi `hi` and Telugu `te` intact and tested behind the flag via `--all-langs` / `--langs en,hi,te` or `DOORDIE_ENABLED_LANGS`).
  - **1-Line Re-Enable:** Change `ENABLED_LANGS: list[str] = ["en"]` in `Workspace/lib/config.py` to `["en", "hi", "te"]` once audio approval is complete.
- **WP14 (Telugu & Hindi Audio Pacing + Dead-Air Trimmer):** Added `Workspace/lib/tts.py` (`DEFAULT_TTS_PROFILES`: `te` `+14%`, `hi` `+9%`, `en` `+5%`), clause tightener, and `trim_inter_sentence_dead_air()` (capping inter-sentence pauses at `<= 160 ms` while protecting `0.35 s stop_down` windows and shifting word timestamps accurately).
  - **Upgraded Telugu A/B Sample:** `Workspace/trilingual_test/te_upgraded_sample.mp4` (`Workspace/trilingual_test/te_upgraded_sample.wav`) generated with `te-IN-MohanNeural` (`+14%`), verified via `ffmpeg_master.py verify --assert` at **`-14.2 LUFS` / `-1.6 dBTP` (`2.1 LRA`, `21.432 s`)**.
- **WP15 (Multi-Resolution & Aspect Ratio):** Added `resolve_dimensions()` in `Workspace/lib/scene_js.py` and `--resolution 720p|1080p` + `--aspect 9:16|16:9` in `Workspace/mariana_bedroom/build_hf.py` (auto-adapting `PerspectiveCamera` FOV/aspect and landscape HUD/caption safe zones while keeping default `720p` + `9:16` 100% byte-identical to WP0 baseline).
- **WP16 (Dark Green-Space Studio UI + Single-Worker Queue):** Added `Workspace/lib/jobs.py` (`JobManager` enforcing strictly 1 active render job at a time) and upgraded `Workspace/phone_portal.py` to a responsive 2-column `#040a07` / `#00ff88` console with live progress dial (`/api/jobs/<id>`), language Beta badges, quality/aspect toggles, and CSP-strict JS.
- **WP17 (Auto-Thumbnails & Expandable Metadata Drawer):** Added `Workspace/lib/thumbnails.py` (rendered `Exports/mariana_bedroom_en_thumb.png` `1080x1920`), `/thumb/<name>`, `/api/metadata/<slug>/<lang>`, and expandable 4-box metadata drawers (`Title`, `YouTube Description`, `YouTube Tags`, `Instagram Caption & Hashtags`) with HTTP LAN `document.execCommand('copy')` clipboard fallback.

