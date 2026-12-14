# Contributing to DoOrDie Studio

## Core Workflow Invariants
1. Keep `.agents/skills/**` untouched (only `studio-pipeline/SKILL.md` doc updates belong here).
2. Keep defaults identical to calibrated behavior (`--scale 1.0`, `--density-mode legacy`, English HUD badges unless `--localize-hud`).
3. Never commit secrets, OAuth tokens, `.portal_pin`, or rendered `.mp4`/`.wav` binaries.
4. Keep heavy Chrome/FFmpeg work behind the 8 GB RAM single-process lock (`TEMP`/`TMP`/`REMOTION_TMP=E:/doordie/remotion-tmp` on Windows).

## Running Checks
- Windows: `./run.ps1 lint; ./run.ps1 test`
- Linux / macOS: `make lint && make test`
- Dry-run publisher: `python Workspace/publish_social.py --publish mariana_bedroom --langs en,hi,te --platforms youtube,instagram --dry-run`
