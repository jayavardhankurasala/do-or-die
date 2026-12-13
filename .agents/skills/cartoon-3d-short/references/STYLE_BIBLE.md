# Reference Channel Style Bible (Full Native-FPS Calibrated, 2026-12-13)

Private study only. Calibrated across **100% of native frames (`16,186` frames)** of `E:\doordie\References\video1.mp4`–`video5.mp4` (`164` `10x10` contact sheets + `50` `4x4` burst strips, full telemetry in `Workspace/all_frames_telemetry.json`, per-video logs in `Workspace/notes_video1..5.md`).

---

## 1. Format & Delivery
- **Aspect & Frame Rate:** Vertical `9:16` (`1080x1920` @ `30` or `60` fps; refs: `video1` `1080x1920` @ `59.808` fps / `5287` frames, `video2–5` `720x1280` @ `30.0` fps / `1829–3174` frames).
- **Runtime:** `61–106 s` (Style A `88–106 s`, Style B `61 s`). Voice starts immediately (`frame 1–6`); zero intro logo or outro CTA.
- **Audio Master:** `-14.1` to `-14.3 LUFS` integrated, LRA `1.9–3.9 LU`, ceiling `-1.0 dBTP` (refs `-0.2` to `-3.0 dBTP`). Dense frame-locked SFX (`1.26–1.46` strong transients/s; `2.03–2.34` onsets/s).

## 2. Two Reference Visual Styles

### Primary Style A — 3D Cel-Shaded Cutaway (`video1`–`video4`)
- **Outlines & Shading:** Crisp near-black ink outlines (`#0b0a0c`, `~2–3.5 px` @1080p, `1.84%–4.81%` pixel share) on 3D props/architecture + two-tone cel shading. Character cards sit on `NOINK`.
- **Cutaways & X-Ray:** Translucent ghost exterior (`~25–35%` alpha) cross-fading in over **`5 f` (`83 ms` @60fps)** and out over **`10 f` (`167 ms`)** (`video1`), plus sliced earth cross-sections (`video1`, `video3`) and wall-off house interiors traversed by continuous camera pans (`video4`, `video2`).
- **Overlays, PiP Cards & Callouts:**
  - Rounded PiP inset cards (`video4`: `3–5 f` scale-up, `2–3 f` scale-down).
  - Speed badges `>>` (during fast assembly montages `42–186 f` @30fps / `93–223 f` @60fps) and `<<` (flashbacks/rewinds).
  - Bold yellow-gold (`#F2C94C`–`#FBBF24`) / cyan / red callouts with thick black stroke, typing in letter-by-letter over **`4–13 f` (`67–217 ms`)** and shrinking out over **`3–9 f`**, often paired with a golden-amber highlight wash on the hero component (`video1`).
  - Comic speech bubbles (`video3`: `3–6 f` pop) and literal 2D analogy sprites (`video1` umbrella, wet-table glass).
- **Tone & Palette:** `luma_p50 = 0.448–0.498`, `non-ink p5 = 0.200–0.271` (never crushed black), `p95 = 0.672–0.860`, `sat_mean = 0.255–0.418`. Storm hexes: `#99a559`, `#54565b`, `#958a79`, `#6d7477`, `#5a3623`; Suburban/Habitat: `#4d944d`, `#769c55`, `#c3b493`, `#b78c64`, `#8a674b`, `#58737c`; Night: `#172557`, `#33465b`.
- **Captions (Style A):** Lower-middle at **`31.5%–31.6%` from bottom** (`67.0%–69.8%` from top), `95.4%–99.7%` coverage, lowercase bold white sans with thick black outline + soft shadow, `1–2` words (`3.34–4.58 pops/s`), median hold **`7–8 f` (`233–267 ms`)** @30fps / **`11 f` (`184 ms`)** @60fps, **`28%–56%` instant 1-frame snaps** (`bounce_settle = 1–2 f`). Suppressed cleanly during major full-frame title callouts.

### Secondary Style B — 3D Dollhouse Dual-Tone Cutaway (`video5`)
- **Architecture & Shading:** Multi-story dollhouse cross-section (bedroom + floor joists + soil + bunker) with **no heavy world ink** (`1.49%` edge dark share).
- **Dual-Tone Lighting:** Warm tungsten/wood/earth (`#884929`, `#897568`, `#426669`) contrasted against deep violet-indigo (`#292436`, `#56484b`) and cool blue-violet monitor/LED bounce (`#8595bd`, `#5d6a95`), plus reactive monitor flashes (red on scream `25 f`, gold on victory `10 f`).
- **Tone:** Moody `luma_p50 = 0.317`, `p5 = 0.159`, `p95 = 0.650`, `sat_p90 = 0.679`.
- **Captions (Style B):** **ALL-CAPS** bold white sans with black drop-shadow/stroke, `1–3` words (`2.19 pops/s`), **`40.3%` from bottom** (`58.6%–60.8%` from top), median hold **`13.0 f` (`433 ms`)** (`7–28 f`), `47.3%` 1-frame snaps, `bounce_settle = 2.0 f` (`67 ms`).

## 3. Frame-Accurate Motion, Retention & Sync Rules
- **Symmetric Ease-In-Out Camera (`Atk/Rel = 0.98–1.02`):** `24–43` motion bursts per video; burst duration `16–38 f` (`533–1267 ms`) @30fps (`22 f` / `368 ms` @60fps). Whip-pans execute in **`7–15 f` (`233–500 ms`)** @30fps without synthetic motion blur; window/roof fly-throughs take **`3–7 f` (`50–117 ms`)** @60fps; elevator cranes take **`11–60 f`** (Style B).
- **Zero Static Holds:** True static runs `>= 4 f` stay at **`0.33%–4.49%`** of frames; keep `0.15–0.35 %/f` push-ins or active prop motion.
- **Audio-Visual Lead:** Visual prop snaps, reveals, and motion bursts trigger **`0–2 frames` (`1.7–51.7 ms`) BEFORE** their audio onset / SFX peak; caption word swaps sit within `±1 frame` (`-6.7` to `+13.3 ms` Style A; `-46.7 ms` Style B).
- **Retention Script Formula:** Hook (`"If you [X]..."`) at `0–4s` -> `"But [problem] -> So you [fix] -> That's [named thing]"` every `4–7s` -> Callback Twist / seamless loop ending (`video2–5`) in the final `4–7s`.
- **Film Grain:** **OFF** across both styles.
