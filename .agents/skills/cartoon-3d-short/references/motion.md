# Motion, Easing, Caption Timing & Audio Sync (Full Native-FPS Telemetry)

Mirror of `references/reports/motion.md` — calibrated across all **16,186 native frames** (`video1` @ 59.808 fps, `video2–5` @ 30.0 fps).

## Summary Targets
- **Camera Easing:** Symmetric ease-in-out (`attack/release = 0.98–1.02`). Burst durations: `16–38 f` (`533–1267 ms`) @30fps, `22 f` (`368 ms`) @60fps.
- **Whip-Pans & Fly-Throughs:** `7–15 f` (`233–500 ms`) @30fps crisp whip-pans (no blur smear); `3–7 f` (`50–117 ms`) @60fps window/roof fly-throughs; `11–60 f` vertical elevator cranes (Style B).
- **Static Holds:** Keep true static `>= 4 f` runs under `< 5%` (`0.33%–4.49%` measured); maintain `0.15–0.35 %/f` creeping push-in.
- **Impact Shakes & Flashes:** `6–15 f` (`100–500 ms`) shakes; `5–12 f` (`167–400 ms`) cream/amber/white flashes.
- **Pop-Ins & Fades:** X-ray fades `5–10 f` (`83–167 ms`); PiP cards scale-up `3–5 f`, scale-down `2–3 f`; title callouts typewriter `4–13 f`, shrink-out `3–9 f`.
- **Captions:** Style A `3.34–4.58 pops/s`, median hold `7–8 f` (`233–267 ms`) @30fps / `11 f` (`184 ms`) @60fps, `1–2 f` bounce settle (`31.5%` from bottom). Style B `2.19 pops/s`, ALL-CAPS `13 f` (`433 ms`) median hold, `2 f` bounce (`40.3%` from bottom).
- **Audio-Visual Sync:** Visual reveals & prop snaps lead SFX/word onsets by **`0–2 frames` (`-1.7` to `-51.7 ms`)**.

See [reports/motion.md](file:///E:/doordie/.agents/skills/cartoon-3d-short/references/reports/motion.md) for per-video tables.
