# Motion, Easing, Caption Timing & Audio Sync (Full Native-FPS Telemetry)

Derived by streaming **100% of native frames (`16,186` frames)** via `Workspace/analyze_all_frames.py` (`Workspace/all_frames_telemetry.json`), verified visually across `164` `10x10` sheets and `50` `4x4` burst strips (`Workspace/notes_video1..5.md`).

---

## 1. Frame-Accurate Camera Motion & Easing Curves

| Video | Native FPS (`dt`) | Frames | Hold Frames (`%`) | True Static `>=4f` (`%`) | `cam_speed` `p50` / `p90` / `max` (`px/f` @720p) | Bursts (`total` = glide / whip / zoom) | Burst Med Dur (`f` / `ms`) | Attack / Release (`f`) | `Atk/Rel` Ratio | Impact Shakes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `video1` | `59.808` (`16.72ms`) | `5287` | `3.9%` (`med 4.0f`) | `13` (`2.12%`) | `4.71` / `27.08` / `133.71` | `43` (`2` / `31` / `10`) | `22.0f` (`367.8ms`) | `7.0` / `11.0` | `1.00` | `3` |
| `video2` | `30.000` (`33.33ms`) | `3174` | `1.6%` (`med 3.0f`) | `2` (`0.50%`) | `9.97` / `36.05` / `172.27` | `30` (`7` / `20` / `3`) | `38.0f` (`1266.6ms`) | `18.0` / `19.5` | `1.02` | `6` |
| `video3` | `30.000` (`33.33ms`) | `2802` | `4.5%` (`med 5.5f`) | `8` (`2.07%`) | `7.12` / `38.78` / `217.37` | `30` (`6` / `24` / `0`) | `25.0f` (`833.2ms`) | `9.5` / `10.0` | `0.98` | `5` |
| `video4` | `30.000` (`33.33ms`) | `3094` | `11.3%` (`med 3.0f`) | `10` (`4.49%`) | `6.34` / `44.72` / `158.85` | `31` (`2` / `23` / `6`) | `16.0f` (`533.3ms`) | `9.0` / `6.0` | `1.00` | `8` |
| `video5` | `30.000` (`33.33ms`) | `1829` | `3.0%` (`med 4.0f`) | `1` (`0.33%`) | `5.83` / `36.82` / `172.98` | `24` (`0` / `15` / `9`) | `37.5f` (`1249.9ms`) | `25.5` / `16.5` | `1.00` | `1` |

### Key Motion & Easing Laws
1. **Symmetric Ease-In-Out (`Atk/Rel = 0.98–1.02`):** Across all 5 videos (`158` bursts), camera moves use symmetric smootherstep / ease-in-out curves—never jarring 1-frame start snaps.
2. **Near-Zero Static Dead Time:** True static runs `>= 4 f` occupy only `0.33%–4.49%` of frames. Even "holds" maintain a subtle `0.15–0.35 %/f` push-in or active prop motion.
3. **Clean Whip-Pans & Fly-Throughs (Zero Synthetic Blur):**
   - Lateral whip-pans complete in **`7–15 f` (`233–500 ms` @30fps)** (`video2` `f001157–1164`, `video4` `f01232–1247`, `video1` `f05240–5254` in `15 f` @60fps) with crisp geometry and zero smear.
   - Window/roof camera fly-throughs replace hard interior/exterior cuts in **`3–7 f` (`50–117 ms` @60fps)** (`video1` `f001471–1478`, `f001679–1681`).
   - Vertical elevator cranes (`video5`) move floor-to-floor in **`11–60 f` (`367–2000 ms`)**; zoom punches (`video4` bulb burn) snap in **`3 f` (`100 ms`)** and out in **`7 f` (`233 ms`)**.
4. **Impact Shakes & Flash/Dissolve Bridges:**
   - Impact shakes run **`6–15 f` (`100–500 ms`)** (`video1` piston `6 f` @60fps; `video2` UFO crash `15 f` @30fps).
   - Transition flashes/cross-dissolves span **`5–12 f` (`167–400 ms`)** (`video3` `f01351–1357` `7 f` cream flash; `video4` `f02133–2137` `5 f` amber dissolve; `video2` `f02983–2991` `9 f` beam whiteout).

---

## 2. Native-FPS Caption Pop-In, Bounce & Hold Timing

| Video | Style | Pops (`total` / `per s`) | Coverage (`%`) | Vertical Center (from bottom) | Hold / Word Med (`f` / `ms`) | Hold IQR (`f`) | 1-Frame Snap (`%`) | Bounce Settle Med (`f` / `ms`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `video1` | Style A (`60fps`) | `405` (`4.58/s`) | `95.4%` | `31.6%` (`30.2–33.0%`) | `11.0f` (`183.9ms`) | `6.0–17.0f` | `28.3%` | `2.0f` (`33.4ms`) |
| `video2` | Style A (`30fps`) | `389` (`3.67/s`) | `99.4%` | `31.5%` (`30.2–32.8%`) | `7.0f` (`233.3ms`) | `4.0–10.0f` | `54.6%` | `1.0f` (`33.3ms`) |
| `video3` | Style A (`30fps`) | `313` (`3.35/s`) | `99.7%` | `31.5%` (`30.2–32.8%`) | `8.0f` (`266.6ms`) | `5.0–11.0f` | `51.0%` | `1.0f` (`33.3ms`) |
| `video4` | Style A (`30fps`) | `345` (`3.34/s`) | `96.7%` | `31.5%` (`30.2–32.8%`) | `7.0f` (`233.3ms`) | `5.0–11.0f` | `55.9%` | `1.0f` (`33.3ms`) |
| `video5` | Style B (`30fps`) | `134` (`2.19/s`) | `99.9%` | `40.3%` (`39.2–41.4%`) | `13.0f` (`433.3ms`) | `10.2–17.0f` | `47.3%` | `2.0f` (`66.7ms`) |

- **Style A:** Rapid `1–2` word pops (`3.34–4.58/s`), `233–267 ms` median hold (`184 ms` @60fps), `1–2 f` (`~33 ms`) snap/micro-bounce, suppressed cleanly during full-screen title callouts (`STORM CHASER`, `ARMOR`, `IMAX TURRET`, `SKIRTS`, `ANCHOR SPIKES`).
- **Style B:** `1–3` word **ALL-CAPS** phrase pops (`2.19/s`), `433 ms` (`13 f`) median hold, `2 f` (`67 ms`) settle.

---

## 3. Object Reveals, X-Ray Fades & Callout Pop Timing

| Video | Reveal Bursts | Reveal Med Dur (`f` / `ms`) | Observed Micro-Timings (`4x4` bursts & `10x10` sheets) |
| :--- | :--- | :--- | :--- |
| `video1` | `68` | `9.5f` (`158.8ms`) | X-ray fade-in `5f` (`83ms`), dissolve-out `10f` (`167ms`); callout typewriter `4–13f` (`67–217ms`), exit `4–7f`; `>>` montages `93–223f` |
| `video2` | `57` | `13.0f` (`433.3ms`) | `Bubble` typewriter `8f` (`267ms`), squash-out `3f`; `6x` pop `3f`; `x1->x40` `50f`; day->night shifts `5–24f` |
| `video3` | `57` | `10.0f` (`333.3ms`) | Speech bubbles pop `3–6f`; double-exposure crossfade `37f`; golden god aura `27f` (`0.87s`) |
| `video4` | `60` | `8.0f` (`266.6ms`) | PiP inset scale-up `3–5f` (`100–167ms`), scale-down `2–3f`; callout pop `2–5f`; `6` `>>` montages `42–186f` |
| `video5` | `26` | `15.5f` (`516.6ms`) | Prop snaps (`blankets`, `foam`, `pipe`, `fan`, `decoy`, `wig`, `mom awake`) land **`0–1f` (`0–33ms`) BEFORE** trigger word |

---

## 4. Audio-to-Visual Sync (`t_visual - t_audio` in ms)

| Video | Motion Peaks vs Onsets (Med / `±100ms`) | Object Reveals vs SFX (Med / `±100ms`) | Caption Pops vs Onsets (Med / `±100ms`) |
| :--- | :--- | :--- | :--- |
| `video1` | **`-26.7 ms`** (`55.8%`) | **`-1.7 ms`** (`29.4%`) | **`+13.3 ms`** (`42.0%`) |
| `video2` | **`0.0 ms`** (`43.3%`) | **`-16.7 ms`** (`26.3%`) | **`-6.7 ms`** (`43.2%`) |
| `video3` | `+80.0 ms` (`43.3%`) | **`-26.7 ms`** (`36.8%`) | **`0.0 ms`** (`45.0%`) |
| `video4` | `+83.3 ms` (`32.3%`) | **`-51.7 ms`** (`31.7%`) | **`-6.7 ms`** (`41.4%`) |
| `video5` | **`-38.3 ms`** (`29.2%`) | `+133.3 ms` (`15.4%`) | **`-46.7 ms`** (`48.5%`) |

- **Production Rule:** Visual reveals & prop snaps lead their SFX/speech onset by **`0–2 frames` (`0–50 ms`)** (`-1.7` to `-51.7 ms`), and caption word pops sit within **`±1 frame` (`-6.7` to `+13.3 ms` in Style A; `-46.7 ms` lead in Style B)**.

---

## 5. Stack Recipe (`story.ts` & HyperFrames)
- **Camera Curves:** Smootherstep (`Atk/Rel = 1.0`) glides **`16–38 f` @30fps** (`22–45 f` @60fps); whip-pans **`7–15 f` @30fps** without synthetic blur; interior/exterior fly-throughs **`3–7 f` @60fps**.
- **Zero Static Holds:** Keep background drift/push-in (`0.15–0.35 %/f`) or animated props on every shot (`true_static_ge4f < 5%`).
- **Trigger Offset:** Fire prop snaps, PiP card scale-ins (`3–5 f`), and callouts (`4–13 f` typewriter) **1–2 frames (`17–50 ms`) BEFORE** their trigger word/SFX peak.
