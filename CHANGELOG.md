# Changelog

## [v2.0] — Dark Green-Space Studio UI & Golden Prompt - 2026-12-14
### Added & Hardened (WP11–WP17)
- **WP11:** Added closed-loop `Workspace/scorecard.py` (`analyze_all_frames` + `lib/onsets.py` + `ebur128`) and generated measured baselines (`Workspace/mariana_bedroom/qa/scorecard_{en,hi,te}.json`).
- **WP12:** Updated `Workspace/daily_automation_prompt.md` with `Inputs/_done/` tracking, `facts.md` citation gate, `try/finally` `remotion-tmp` cleanup, and `--dry-run`-only social publish guard.
- **WP13:** Added `Workspace/lib/config.py` (`ENABLED_LANGS = ["en"]` default gate, `--all-langs` / `DOORDIE_ENABLED_LANGS` override) across audio, voice, publisher, and scorecard CLIs.
- **WP14:** Added `Workspace/lib/tts.py` with tuned Indic prosody profiles (`+14%` Telugu `te-IN-MohanNeural`, `+9%` Hindi `hi-IN-MadhurNeural`), clause tightening, `trim_inter_sentence_dead_air()` timestamp shifter, and verified A/B sample (`Workspace/trilingual_test/te_upgraded_sample.mp4`).
- **WP15:** Added multi-resolution & aspect ratio support (`720p`/`1080p` × `9:16`/`16:9`) in `Workspace/lib/scene_js.py` and `build_hf.py` with automatic camera FOV/aspect & landscape caption adaptation.
- **WP16:** Upgraded `Workspace/phone_portal.py` to the 2-column **Dark Green-Space Studio UI** (`#040a07`/`#00ff88`), backed by `Workspace/lib/jobs.py` sequential 1-render-at-a-time worker queue (`Workspace/jobs/`).
- **WP17:** Added `Workspace/lib/thumbnails.py` sequential auto-thumbnail renderer (`Exports/<slug>_<lang>_thumb.png`), `/thumb/`, `/api/metadata/<slug>/<lang>`, and expandable 4-box metadata drawers with HTTP LAN `document.execCommand('copy')` fallback.

## [upgrade/10-of-10] - 2026-12-14 (WP0–WP10 Golden Prompt Foundation)
### Added & Hardened
- **WP0:** Recorded deterministic baseline hashes (`hf/`, `audio/`), MP4 probes, and static lints in `Workspace/_baseline/`.
- **WP1:** Hardened `phone_portal.py` with per-IP brute-force rate limiting (`429`), byte-safe `hmac.compare_digest`, per-session tokens (`HttpOnly; SameSite=Strict`), `413` payload guard, RFC 7233 suffix/HEAD/416 support, unique slug queueing, CSP nonce, and `tests/test_portal.py`.
- **WP2:** Hardened `publish_social.py` with per-slot error isolation + immediate IST logging, `publish_state.json` idempotency, `Authorization: Bearer` headers + secret redaction, `429`/`5xx` exponential backoff, `ffprobe` 9:16/duration preflight, Drive interstitial checks, lazy Google imports, and `containsSyntheticMedia`.
- **WP3:** Replaced Windows `NUL` sinks with `os.devnull`, handled `-inf` + `dynamic` fallback in `ffmpeg_master.py`, added `verify --assert`, smoothed `5 ms` `stop_down` pocket fades, split motivated vs filler hit density, and added `--density-mode motivated`.
- **WP4:** Externalized `script_{en,hi,te}.md` with inline markers, unified single-stream TTS fallback, prioritized Indic `SentenceBoundary` timing with `timing_confidence`, and recorded `tool_versions`.
- **WP5:** Escaped captions in `build_hf.py`, fixed `duration_s` reading, vendored `gsap.min.js` locally (`VENDOR_HASHES.json`), stashed early `hf-seek` events, exposed `__sceneReady`, and added opt-in `--scale` and `--localize-hud`.
- **WP6:** Extracted `Workspace/lib/onsets.py`, handled `ffprobe N/A nb_frames`, and made `curate_bursts.py` idempotent with `.bak` backup.
- **WP7:** Pinned Blender `4.2.3` SHA-256, fixed `PERC_LOSSLESS` (CRF 17), defaulted headless Cycles `OPTIX`/`CUDA`, wired optional `scene_spec.json`, and added `ffprobe` verification.
- **WP8:** Extracted shared `Workspace/lib/`, added `DOORDIE_ROOT` portability + cross-platform Chrome discovery, consolidated vendor assets into `Workspace/_shared/vendor/`, archived `test_short_{01,02}`, and added `package.json`, `.python-version`, `Makefile`, `run.ps1`.
- **WP9:** Added JSON Schemas (`Workspace/schemas/`), 29 passing pytest unit/golden/schema tests, `.pre-commit-config.yaml`, and GitHub Actions CI.
- **WP10:** Reconciled docs (`PCFShadowMap`, canvas vs export resolution, pre-AAC vs final dBTP, actual voice LUFS), added `LICENSE`, `THIRD_PARTY_NOTICES.md`, `.editorconfig`, `CONTRIBUTING.md`, `CHANGELOG.md`.

## [v1.0] - 2026-12-13
- Initial trilingual Style A pipeline release (`mariana_bedroom_{en,hi,te}.mp4`, `/social-publisher`, diegetic 3D stencil rule).
