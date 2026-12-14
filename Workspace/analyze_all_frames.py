import argparse
import gc
import json
import sys
from pathlib import Path

import av
import numpy as np
from PIL import Image
from scipy import ndimage

WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.onsets import detect_audio_onsets  # noqa: E402
from lib.paths import REFERENCES_DIR, TMP_DIR, configure_temp_env  # noqa: E402

configure_temp_env()
TMP_ROOT = TMP_DIR
REFS_DIR = REFERENCES_DIR
ALL_FRAMES_DIR = REFS_DIR / "all_frames"
REFS_METRICS_PATH = WORKSPACE_DIR / "refs_metrics.json"
OUT_TELEMETRY_PATH = WORKSPACE_DIR / "all_frames_telemetry.json"

W_SMALL, H_SMALL = 180, 320
W_CAP, H_CAP = 360, 640
SCALE_TO_720 = 720.0 / W_SMALL  # 4.0

# 4 background tiles on 180x320 (avoiding caption band 54%-74% = rows 173..237)
TILES = [
    ("top_left", 24, 96, 8, 84),
    ("top_right", 24, 96, 96, 172),
    ("mid_upper", 96, 168, 18, 162),
    ("bot_strip", 244, 308, 12, 168),
]


def get_video_timing(video_path: Path, expected_count: int):
    with av.open(str(video_path)) as container:
        if not container.streams.video:
            raise ValueError(f"No video stream found in {video_path}")
        st = container.streams.video[0]
        avg_fps = float(st.average_rate or st.base_rate or 30)
        r_fps = float(st.base_rate or st.guessed_rate or st.average_rate or 30)
        width, height = int(st.width), int(st.height)
        pts_ms = [
            round(float(frame.pts * frame.time_base) * 1000.0, 2)
            for frame in container.decode(st)
            if frame.pts is not None
        ]
        if container.duration is not None:
            dur = float(container.duration / av.time_base)
        elif st.duration is not None:
            dur = float(st.duration * st.time_base)
        else:
            dur = (pts_ms[-1] / 1000.0 + 1.0 / avg_fps) if pts_ms else 0.0
        nb_frames = int(st.frames or len(pts_ms) or expected_count)

    if len(pts_ms) < expected_count:
        dt_ms = 1000.0 / avg_fps
        pts_ms = [round(i * dt_ms, 2) for i in range(expected_count)]
    else:
        pts_ms = pts_ms[:expected_count]

    return {
        "width": width,
        "height": height,
        "r_fps": round(r_fps, 3),
        "avg_fps": round(avg_fps, 3),
        "frame_dt_ms": round(1000.0 / avg_fps, 2),
        "nb_frames": nb_frames,
        "duration_s": round(dur, 3),
    }, pts_ms


def phase_corr_shift(tile_a: np.ndarray, tile_b: np.ndarray):
    # Zero-mean + 2D Hann window
    h, w = tile_a.shape
    a = tile_a - tile_a.mean()
    b = tile_b - tile_b.mean()
    ea = float(np.std(a))
    eb = float(np.std(b))
    if ea < 0.012 or eb < 0.012:
        return 0.0, 0.0, 0.0

    wy = np.hanning(h)[:, None]
    wx = np.hanning(w)[None, :]
    win = (wy * wx).astype(np.float32)

    fa = np.fft.rfft2(a * win)
    fb = np.fft.rfft2(b * win)
    cross = fb * np.conj(fa)
    mag = np.abs(cross) + 1e-8
    R = cross / mag
    corr = np.fft.irfft2(R, s=(h, w))

    idx = int(np.argmax(corr))
    py, px = divmod(idx, w)
    peak_val = float(corr[py, px])

    # Subpixel quadratic fit around peak
    ym = (py - 1) % h
    yp = (py + 1) % h
    xm = (px - 1) % w
    xp = (px + 1) % w
    denom_y = 2.0 * (corr[ym, px] - 2.0 * peak_val + corr[yp, px])
    denom_x = 2.0 * (corr[py, xm] - 2.0 * peak_val + corr[py, xp])
    sub_y = (corr[ym, px] - corr[yp, px]) / denom_y if abs(denom_y) > 1e-6 else 0.0
    sub_x = (corr[py, xm] - corr[py, xp]) / denom_x if abs(denom_x) > 1e-6 else 0.0
    sub_y = float(np.clip(sub_y, -0.5, 0.5))
    sub_x = float(np.clip(sub_x, -0.5, 0.5))

    dy = py + sub_y
    dx = px + sub_x
    if dy > h / 2.0:
        dy -= h
    if dx > w / 2.0:
        dx -= w
    return float(dx), float(dy), peak_val


def extract_audio_onsets(video_path: Path, slug: str):
    chunks = []
    with av.open(str(video_path)) as container:
        if not container.streams.audio:
            return [], []
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=48000)
        for frame in container.decode(audio=0):
            chunks.extend(out.to_ndarray().reshape(-1) for out in resampler.resample(frame))
        chunks.extend(out.to_ndarray().reshape(-1) for out in resampler.resample(None))
    if not chunks:
        return [], []
    return detect_audio_onsets(np.concatenate(chunks).astype(np.float32, copy=False), sr=48000)


def group_runs(mask: np.ndarray, min_len: int = 1):
    runs = []
    n = len(mask)
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            if (j - i + 1) >= min_len:
                runs.append((i, j))
            i = j + 1
        else:
            i += 1
    return runs


def summarize_sync(event_times_ms: list, ref_times_ms: list):
    if not event_times_ms or not ref_times_ms:
        return {"count": len(event_times_ms), "matched_within_50ms_pct": 0.0, "matched_within_100ms_pct": 0.0, "median_signed_offset_ms": None, "mean_abs_offset_ms": None}
    ref_arr = np.array(ref_times_ms, dtype=np.float64)
    offsets = []
    for t in event_times_ms:
        idx = int(np.argmin(np.abs(ref_arr - t)))
        offsets.append(t - ref_arr[idx])  # negative = visual before audio
    off = np.array(offsets, dtype=np.float64)
    abs_off = np.abs(off)
    return {
        "count": len(event_times_ms),
        "matched_within_50ms_pct": round(float((abs_off <= 50.0).mean()) * 100.0, 1),
        "matched_within_100ms_pct": round(float((abs_off <= 100.0).mean()) * 100.0, 1),
        "median_signed_offset_ms": round(float(np.median(off)), 1),
        "p25_signed_offset_ms": round(float(np.percentile(off, 25)), 1),
        "p75_signed_offset_ms": round(float(np.percentile(off, 75)), 1),
        "mean_abs_offset_ms": round(float(abs_off.mean()), 1),
    }


def analyze_video(
    slug: str,
    refs_metrics: dict,
    vid_path: Path | None = None,
    frames_dir: Path | None = None,
):
    vid_path = vid_path or (REFS_DIR / f"{slug}.mp4")
    frames_dir = frames_dir or (ALL_FRAMES_DIR / slug)
    frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    n_frames = len(frame_files)
    meta, pts_ms = get_video_timing(vid_path, n_frames)
    fps = meta["avg_fps"]
    is_60 = fps > 45.0

    # Audio onsets
    onset_ms, sfx_ms = extract_audio_onsets(vid_path, slug)
    if slug in refs_metrics:
        refs_metrics[slug]["audio_metrics"]["audio_onset_count"] = len(onset_ms)
        refs_metrics[slug]["audio_metrics"]["onset_density_per_sec"] = round(len(onset_ms) / meta["duration_s"], 2)
        refs_metrics[slug]["audio_metrics"]["strong_sfx_transient_count"] = len(sfx_ms)
        refs_metrics[slug]["audio_metrics"]["strong_sfx_per_sec"] = round(len(sfx_ms) / meta["duration_s"], 2)
        refs_metrics[slug]["audio_metrics"]["onset_timestamps_ms"] = onset_ms
        refs_metrics[slug]["audio_metrics"]["strong_sfx_timestamps_ms"] = sfx_ms

    # Caption band rows on 360x640
    cap_r0 = int(0.54 * H_CAP)
    cap_r1 = int(0.74 * H_CAP)
    # Non-caption mask on 180x320 (exclude 54%..74% = rows 173..237)
    noncap_mask_180 = np.ones((H_SMALL, W_SMALL), dtype=bool)
    noncap_mask_180[int(0.54 * H_SMALL) : int(0.74 * H_SMALL), :] = False

    # Per-frame streaming arrays
    cam_dx = np.zeros(n_frames, dtype=np.float32)
    cam_dy = np.zeros(n_frames, dtype=np.float32)
    cam_zoom_pct = np.zeros(n_frames, dtype=np.float32)
    cam_speed = np.zeros(n_frames, dtype=np.float32)
    mad_noncap = np.zeros(n_frames, dtype=np.float32)
    fg_p98_diff = np.zeros(n_frames, dtype=np.float32)
    badge_diff = np.zeros(n_frames, dtype=np.float32)
    mean_luma = np.zeros(n_frames, dtype=np.float32)
    ink_fracs = np.zeros(n_frames, dtype=np.float32)

    cap_area = np.zeros(n_frames, dtype=np.int32)
    cap_w = np.zeros(n_frames, dtype=np.int32)
    cap_h = np.zeros(n_frames, dtype=np.int32)
    cap_y0 = np.zeros(n_frames, dtype=np.float32)
    cap_y1 = np.zeros(n_frames, dtype=np.float32)
    cap_iou = np.ones(n_frames, dtype=np.float32)

    prev_y180 = None
    prev_cap_mask = None

    for idx, fpath in enumerate(frame_files):
        with Image.open(fpath) as im:
            im_rgb = im.convert("RGB")
            arr360 = np.asarray(im_rgb.resize((W_CAP, H_CAP), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
            arr180 = np.asarray(im_rgb.resize((W_SMALL, H_SMALL), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0

        y180 = 0.2126 * arr180[:, :, 0] + 0.7152 * arr180[:, :, 1] + 0.0722 * arr180[:, :, 2]
        mean_luma[idx] = float(y180[noncap_mask_180].mean())
        local_max_y = ndimage.maximum_filter(y180, size=3)
        ink_fracs[idx] = float(((y180 < 0.22) & ((local_max_y - y180) > 0.14)).mean())

        if prev_y180 is not None:
            # 4-tile phase correlation
            tile_shifts = {}
            for name, r0, r1, c0, c1 in TILES:
                dx_t, dy_t, conf_t = phase_corr_shift(prev_y180[r0:r1, c0:c1], y180[r0:r1, c0:c1])
                tile_shifts[name] = (dx_t * SCALE_TO_720, dy_t * SCALE_TO_720, conf_t)

            valid = [v for v in tile_shifts.values() if v[2] > 0.04]
            if not valid:
                valid = list(tile_shifts.values())
            med_dx = float(np.median([v[0] for v in valid]))
            med_dy = float(np.median([v[1] for v in valid]))

            # Estimate zoom from top_left vs top_right & top vs bottom divergence
            tl, tr, bt = tile_shifts["top_left"], tile_shifts["top_right"], tile_shifts["bot_strip"]
            z_samples = []
            if tl[2] > 0.05 and tr[2] > 0.05:
                # tile centers separated by 88 px @180 -> 352 px @720
                z_samples.append((tr[0] - tl[0]) / 352.0 * 100.0)
            if tl[2] > 0.05 and bt[2] > 0.05:
                # vertical centers: 60 vs 276 -> 216 px @180 -> 864 px @720
                z_samples.append((bt[1] - 0.5 * (tl[1] + tr[1])) / 864.0 * 100.0)
            z_pct = float(np.median(z_samples)) if z_samples else 0.0
            # Guard unrealistic spikes on cuts
            if abs(z_pct) > 12.0:
                z_pct = 0.0

            cam_dx[idx] = med_dx
            cam_dy[idx] = med_dy
            cam_zoom_pct[idx] = z_pct
            cam_speed[idx] = float(np.hypot(med_dx, med_dy) + abs(z_pct) * 0.01 * 734.0)

            diff_map = np.abs(y180 - prev_y180)
            noncap_diffs = diff_map[noncap_mask_180]
            mad_noncap[idx] = float(noncap_diffs.mean())
            fg_p98_diff[idx] = float(np.percentile(noncap_diffs, 98))
            badge_diff[idx] = float(diff_map[int(0.03 * H_SMALL) : int(0.18 * H_SMALL), int(0.25 * W_SMALL) : int(0.75 * W_SMALL)].mean())

        # Caption mask on 360x640 band
        band = arr360[cap_r0:cap_r1, :, :]
        y_band = 0.2126 * band[:, :, 0] + 0.7152 * band[:, :, 1] + 0.0722 * band[:, :, 2]
        white = (band[:, :, 0] > 0.82) & (band[:, :, 1] > 0.82) & (band[:, :, 2] > 0.82)
        dark_near = ndimage.binary_dilation(y_band < 0.24, iterations=3)
        cmask = white & dark_near
        area = int(cmask.sum())
        cap_area[idx] = area
        if area >= 35:
            ys, xs = np.where(cmask)
            cap_w[idx] = int(xs.max() - xs.min() + 1)
            cap_h[idx] = int(ys.max() - ys.min() + 1)
            cap_y0[idx] = round(float(cap_r0 + ys.min()) / H_CAP * 100.0, 2)
            cap_y1[idx] = round(float(cap_r0 + ys.max()) / H_CAP * 100.0, 2)

        if prev_cap_mask is not None:
            prev_a = int(prev_cap_mask.sum())
            if area < 35 and prev_a < 35:
                cap_iou[idx] = 1.0
            elif area < 35 or prev_a < 35:
                cap_iou[idx] = 0.0
            else:
                inter = int((cmask & prev_cap_mask).sum())
                union = int((cmask | prev_cap_mask).sum())
                cap_iou[idx] = float(inter) / max(1, union)

        prev_y180 = y180
        prev_cap_mask = cmask

    del prev_y180, prev_cap_mask
    gc.collect()

    # 1. Motion curve statistics
    # Scale speed to per-second and per-frame
    hold_thr = 0.25 if is_60 else 0.35
    move_thr = 1.0 if is_60 else 1.8
    whip_thr = 10.0 if is_60 else 20.0

    # Smooth cam_speed slightly with 3-tap median for burst segmentation (raw kept for peaks)
    spd_smooth = ndimage.median_filter(cam_speed, size=3)
    hold_mask = cam_speed < hold_thr
    static_pixel_mask = (cam_speed < 0.25) & (mad_noncap < 0.008)
    static_runs_ge4 = [r for r in group_runs(static_pixel_mask, min_len=4)]

    hold_runs = group_runs(hold_mask, min_len=2)
    hold_durs_f = [b - a + 1 for a, b in hold_runs]
    hold_durs_ms = [round((b - a + 1) * meta["frame_dt_ms"], 1) for a, b in hold_runs]

    # Burst detection on cam_speed >= move_thr (bridging 1-frame dips)
    raw_move = spd_smooth >= move_thr
    # Bridge single-frame gaps
    move_bridged = ndimage.binary_closing(raw_move, structure=np.ones(3, dtype=bool))
    move_runs = group_runs(move_bridged, min_len=3)

    motion_bursts = []
    for a, b in move_runs:
        seg = cam_speed[a : b + 1]
        pk_rel = int(np.argmax(seg))
        pk_idx = a + pk_rel
        pk_spd = float(seg[pk_rel])
        if pk_spd < move_thr:
            continue
        # Expand to 10% of peak
        t10 = max(0.3, 0.10 * pk_spd)
        s_idx = pk_idx
        while s_idx > 0 and cam_speed[s_idx - 1] >= t10 and (pk_idx - s_idx) < 45:
            s_idx -= 1
        e_idx = pk_idx
        while e_idx + 1 < n_frames and cam_speed[e_idx + 1] >= t10 and (e_idx - pk_idx) < 45:
            e_idx += 1

        atk_f = max(1, pk_idx - s_idx)
        rel_f = max(1, e_idx - pk_idx)
        dur_f = e_idx - s_idx + 1
        mean_z = float(np.mean(np.abs(cam_zoom_pct[s_idx : e_idx + 1])))
        mean_trans = float(np.mean(np.hypot(cam_dx[s_idx : e_idx + 1], cam_dy[s_idx : e_idx + 1])))
        if pk_spd >= whip_thr:
            kind = "whip_pan"
        elif mean_z * 7.34 > mean_trans * 1.1:
            kind = "zoom_punch"
        else:
            kind = "camera_glide"
        motion_bursts.append({
            "kind": kind,
            "start_frame": int(s_idx + 1),
            "peak_frame": int(pk_idx + 1),
            "end_frame": int(e_idx + 1),
            "start_ms": pts_ms[s_idx],
            "peak_ms": pts_ms[pk_idx],
            "duration_frames": int(dur_f),
            "duration_ms": round(dur_f * meta["frame_dt_ms"], 1),
            "attack_frames": int(atk_f),
            "release_frames": int(rel_f),
            "attack_release_ratio": round(atk_f / rel_f, 2),
            "peak_speed_px_per_frame_720p": round(pk_spd, 2),
            "peak_speed_px_per_sec_720p": round(pk_spd * fps, 1),
        })

    # Impact shake detection (alternating sign in dx or dy >= 1.2 px/f for >= 4 frames)
    sign_flip_x = np.zeros(n_frames, dtype=bool)
    sign_flip_y = np.zeros(n_frames, dtype=bool)
    for i in range(1, n_frames):
        sign_flip_x[i] = (cam_dx[i] * cam_dx[i - 1] < 0) and (abs(cam_dx[i]) >= 1.2) and (abs(cam_dx[i - 1]) >= 1.2)
        sign_flip_y[i] = (cam_dy[i] * cam_dy[i - 1] < 0) and (abs(cam_dy[i]) >= 1.2) and (abs(cam_dy[i - 1]) >= 1.2)
    shake_runs = group_runs(sign_flip_x | sign_flip_y, min_len=3)
    impact_shakes = [
        {
            "start_frame": int(a + 1),
            "end_frame": int(b + 1),
            "start_ms": pts_ms[a],
            "duration_frames": int(b - a + 2),
            "duration_ms": round((b - a + 2) * meta["frame_dt_ms"], 1),
            "peak_speed_px_f": round(float(cam_speed[a : b + 1].max()), 2),
        }
        for a, b in shake_runs
    ]

    # 2. Exact caption pop-in, scale bounce, and hold duration
    caption_events = []
    min_gap_f = 3 if is_60 else 2
    for i in range(1, n_frames):
        appeared = (cap_area[i] >= 35) and (cap_area[i - 1] < 35)
        swapped = (cap_area[i] >= 35) and (cap_iou[i] < 0.60)
        if appeared or swapped:
            if not caption_events or (i - caption_events[-1]["_idx"]) >= min_gap_f:
                caption_events.append({"_idx": i, "frame": int(i + 1), "timestamp_ms": pts_ms[i]})

    bounce_durations_f = []
    bounce_overshoots_pct = []
    hold_word_f = []
    hold_word_ms = []

    for k, ev in enumerate(caption_events):
        i = ev["_idx"]
        next_i = caption_events[k + 1]["_idx"] if k + 1 < len(caption_events) else n_frames
        # Find where caption disappears if gap before next_i
        active_end = i
        while active_end + 1 < next_i and cap_area[active_end + 1] >= 35:
            active_end += 1
        span_f = active_end - i + 1
        ev["hold_frames"] = int(span_f)
        ev["hold_ms"] = round(span_f * meta["frame_dt_ms"], 1)
        hold_word_f.append(span_f)
        hold_word_ms.append(ev["hold_ms"])

        # Measure bounce on height/width over first min(span_f, 10) frames
        win_len = min(span_f, 10 if is_60 else 7)
        if win_len >= 4:
            hs = cap_h[i : i + win_len].astype(np.float32)
            ws = cap_w[i : i + win_len].astype(np.float32)
            # Settled baseline = median of latter half
            base_h = float(np.median(hs[win_len // 2 :]))
            base_w = float(np.median(ws[win_len // 2 :]))
            if base_h > 4 and base_w > 4:
                scale_curve = np.maximum(hs / base_h, ws / base_w)
                pk_rel = int(np.argmax(scale_curve))
                pk_scale = float(scale_curve[pk_rel])
                overshoot = (pk_scale - 1.0) * 100.0
                # Settle frame = first frame after peak within 4% of baseline (or if initial scale < 0.96, first frame reaching >= 0.96)
                settle_rel = 0
                if overshoot >= 5.0:
                    for r in range(pk_rel, win_len):
                        if scale_curve[r] <= 1.04:
                            settle_rel = r
                            break
                    else:
                        settle_rel = win_len - 1
                    bounce_durations_f.append(settle_rel + 1)
                    bounce_overshoots_pct.append(round(overshoot, 1))
                elif scale_curve[0] <= 0.94:
                    # Ease-in scale-up pop
                    for r in range(win_len):
                        if scale_curve[r] >= 0.96:
                            settle_rel = r
                            break
                    else:
                        settle_rel = win_len - 1
                    bounce_durations_f.append(settle_rel + 1)
                    bounce_overshoots_pct.append(round((1.0 - float(scale_curve[0])) * -100.0, 1))
                else:
                    bounce_durations_f.append(1)  # Instant 1-frame snap
                    bounce_overshoots_pct.append(0.0)
                ev["pop_settle_frames"] = int(settle_rel + 1)
                ev["overshoot_pct"] = round(overshoot, 1)
        del ev["_idx"]

    # 3. Object reveals, flashes, and scene cuts
    delta_y = np.zeros(n_frames, dtype=np.float32)
    delta_y[1:] = mean_luma[1:] - mean_luma[:-1]
    flash_frames = [
        {"frame": int(i + 1), "timestamp_ms": pts_ms[i], "delta_luma": round(float(delta_y[i]), 3)}
        for i in range(1, n_frames) if delta_y[i] > 0.14 or (mean_luma[i] > 0.88 and delta_y[i] > 0.08)
    ]

    # Localized object reveal bursts (high fg_p98_diff while mad_noncap is moderate -> prop/card pop-in, or badge diff spike)
    fg_base = ndimage.median_filter(fg_p98_diff, size=31 if is_60 else 17)
    fg_excess = np.maximum(0.0, fg_p98_diff - fg_base)
    reveal_thr = max(0.08, float(np.percentile(fg_excess, 85) + 1.5 * np.std(fg_excess)))
    reveal_mask = (fg_excess >= reveal_thr) | (badge_diff >= 0.035)
    reveal_runs = group_runs(ndimage.binary_closing(reveal_mask, structure=np.ones(2, dtype=bool)), min_len=2)
    object_reveals = [
        {
            "start_frame": int(a + 1),
            "end_frame": int(b + 1),
            "start_ms": pts_ms[a],
            "duration_frames": int(b - a + 1),
            "duration_ms": round((b - a + 1) * meta["frame_dt_ms"], 1),
            "peak_fg_diff": round(float(fg_p98_diff[a : b + 1].max()), 3),
            "badge_diff": round(float(badge_diff[a : b + 1].max()), 3),
        }
        for a, b in reveal_runs
    ]

    # Top 10 transition / highest-motion / reveal / pop windows for 4x4 burst strips
    candidates = []
    for b in motion_bursts:
        candidates.append((b["peak_speed_px_per_frame_720p"] * (1.5 if b["kind"] == "whip_pan" else 1.0), b["peak_frame"], f"motion_{b['kind']}"))
    for s in impact_shakes:
        candidates.append((s["peak_speed_px_f"] * 2.0 + 15.0, s["start_frame"], "impact_shake"))
    for f in flash_frames:
        candidates.append((40.0 + f["delta_luma"] * 100.0, f["frame"], "flash_cut"))
    for o in object_reveals:
        candidates.append((o["peak_fg_diff"] * 60.0 + o["badge_diff"] * 120.0, o["start_frame"], "object_reveal"))

    # Also add top caption bounce frames if distinct
    for ev in caption_events:
        if ev.get("overshoot_pct", 0.0) >= 6.0:
            candidates.append((18.0 + ev["overshoot_pct"], ev["frame"], "caption_pop"))

    candidates.sort(key=lambda x: -x[0])
    chosen_bursts = []
    min_sep = 28 if is_60 else 18
    for score, f_idx, label in candidates:
        if all(abs(f_idx - cb["center_frame"]) >= min_sep for cb in chosen_bursts):
            half = 7
            start_f = max(1, min(n_frames - 15, f_idx - half))
            chosen_bursts.append({
                "burst_rank": len(chosen_bursts) + 1,
                "label": label,
                "center_frame": int(f_idx),
                "start_frame": int(start_f),
                "end_frame": int(min(n_frames, start_f + 15)),
                "timestamp_ms": pts_ms[f_idx - 1],
                "score": round(float(score), 2),
            })
        if len(chosen_bursts) >= 10:
            break
    chosen_bursts.sort(key=lambda x: x["start_frame"])
    for k, cb in enumerate(chosen_bursts):
        cb["burst_rank"] = k + 1

    # 4. Audio-to-Visual Sync
    motion_peak_ms = [b["peak_ms"] for b in motion_bursts]
    reveal_start_ms = [o["start_ms"] for o in object_reveals]
    caption_pop_ms = [ev["timestamp_ms"] for ev in caption_events]

    sync_report = {
        "motion_peaks_vs_sfx": summarize_sync(motion_peak_ms, sfx_ms),
        "motion_peaks_vs_all_onsets": summarize_sync(motion_peak_ms, onset_ms),
        "object_reveals_vs_sfx": summarize_sync(reveal_start_ms, sfx_ms),
        "caption_pops_vs_all_onsets": summarize_sync(caption_pop_ms, onset_ms),
        "caption_pops_vs_sfx": summarize_sync(caption_pop_ms, sfx_ms),
    }

    # Summarize motion curves
    whip_pans = [b for b in motion_bursts if b["kind"] == "whip_pan"]
    zoom_punches = [b for b in motion_bursts if b["kind"] == "zoom_punch"]
    glides = [b for b in motion_bursts if b["kind"] == "camera_glide"]

    valid_caps = cap_area >= 35
    if np.any(valid_caps):
        med_y0 = float(np.median(cap_y0[valid_caps]))
        med_y1 = float(np.median(cap_y1[valid_caps]))
        cap_band_bot_pct = round(100.0 - 0.5 * (med_y0 + med_y1), 1)
    else:
        cap_band_bot_pct = None
    ink_share_pct = round(float(ink_fracs.mean()) * 100.0, 2) if n_frames > 0 else 0.0

    return {
        "file": vid_path.name,
        "meta": meta,
        "visual_summary": {
            "caption_band_from_bottom_pct": cap_band_bot_pct,
            "ink_pixel_share_pct": ink_share_pct,
        },
        "audio_summary": {
            "onset_count": len(onset_ms),
            "onset_per_s": round(len(onset_ms) / max(0.1, meta["duration_s"]), 2),
            "strong_sfx_count": len(sfx_ms),
            "strong_sfx_per_s": round(len(sfx_ms) / max(0.1, meta["duration_s"]), 2),
        },
        "motion_summary": {
            "hold_frames_pct": round(float(hold_mask.mean()) * 100.0, 1),
            "hold_run_count": len(hold_runs),
            "hold_median_frames": round(float(np.median(hold_durs_f)), 1) if hold_durs_f else 0.0,
            "hold_median_ms": round(float(np.median(hold_durs_ms)), 1) if hold_durs_ms else 0.0,
            "true_static_runs_ge4f_count": len(static_runs_ge4),
            "true_static_frames_pct": round(float(sum(b - a + 1 for a, b in static_runs_ge4)) / n_frames * 100.0, 2),
            "cam_speed_p50_px_f": round(float(np.median(cam_speed)), 2),
            "cam_speed_p90_px_f": round(float(np.percentile(cam_speed, 90)), 2),
            "cam_speed_max_px_f": round(float(cam_speed.max()), 2),
            "total_motion_bursts": len(motion_bursts),
            "glides_count": len(glides),
            "whip_pans_count": len(whip_pans),
            "zoom_punches_count": len(zoom_punches),
            "burst_median_duration_frames": round(float(np.median([b["duration_frames"] for b in motion_bursts])), 1) if motion_bursts else 0.0,
            "burst_median_duration_ms": round(float(np.median([b["duration_ms"] for b in motion_bursts])), 1) if motion_bursts else 0.0,
            "burst_median_attack_frames": round(float(np.median([b["attack_frames"] for b in motion_bursts])), 1) if motion_bursts else 0.0,
            "burst_median_release_frames": round(float(np.median([b["release_frames"] for b in motion_bursts])), 1) if motion_bursts else 0.0,
            "burst_median_attack_release_ratio": round(float(np.median([b["attack_release_ratio"] for b in motion_bursts])), 2) if motion_bursts else 0.0,
            "impact_shakes_count": len(impact_shakes),
        },
        "caption_summary": {
            "caption_present_frames_pct": round(float((cap_area >= 35).mean()) * 100.0, 1),
            "caption_pop_count": len(caption_events),
            "words_or_beats_per_sec": round(len(caption_events) / meta["duration_s"], 2),
            "hold_per_word_median_frames": round(float(np.median(hold_word_f)), 1) if hold_word_f else 0.0,
            "hold_per_word_p25_p75_frames": [
                round(float(np.percentile(hold_word_f, 25)), 1),
                round(float(np.percentile(hold_word_f, 75)), 1),
            ] if hold_word_f else [0.0, 0.0],
            "hold_per_word_median_ms": round(float(np.median(hold_word_ms)), 1) if hold_word_ms else 0.0,
            "bounce_settle_median_frames": round(float(np.median(bounce_durations_f)), 1) if bounce_durations_f else 1.0,
            "bounce_overshoot_pct_median": round(float(np.median(bounce_overshoots_pct)), 1) if bounce_overshoots_pct else 0.0,
            "bounce_overshoot_pct_p90": round(float(np.percentile(bounce_overshoots_pct, 90)), 1) if bounce_overshoots_pct else 0.0,
            "snap_1frame_pct": round(float(np.mean([1 if d == 1 else 0 for d in bounce_durations_f])) * 100.0, 1) if bounce_durations_f else 0.0,
        },
        "reveal_summary": {
            "flash_frame_count": len(flash_frames),
            "object_reveal_burst_count": len(object_reveals),
            "reveal_median_duration_frames": round(float(np.median([o["duration_frames"] for o in object_reveals])), 1) if object_reveals else 0.0,
            "reveal_median_duration_ms": round(float(np.median([o["duration_ms"] for o in object_reveals])), 1) if object_reveals else 0.0,
        },
        "audio_visual_sync": sync_report,
        "top_10_burst_windows": chosen_bursts,
        "events": {
            "motion_bursts": motion_bursts,
            "impact_shakes": impact_shakes,
            "flash_frames": flash_frames,
            "object_reveals": object_reveals,
            "caption_events": caption_events,
        },
        "pts_ms": pts_ms,
    }


def main():
    parser = argparse.ArgumentParser(description="Analyze all native frames in the reference corpus.")
    parser.add_argument("--refresh", action="store_true", help="Recompute videos already present in telemetry.")
    args = parser.parse_args()
    refs_metrics = json.loads(REFS_METRICS_PATH.read_text(encoding="utf-8")) if REFS_METRICS_PATH.exists() else {}
    telemetry = json.loads(OUT_TELEMETRY_PATH.read_text(encoding="utf-8")) if OUT_TELEMETRY_PATH.exists() else {}
    videos = sorted(
        (path for path in REFS_DIR.glob("video*.mp4") if path.stem.removeprefix("video").isdigit()),
        key=lambda path: int(path.stem.removeprefix("video")),
    )
    if not videos:
        raise FileNotFoundError(f"No References/video*.mp4 files found in {REFS_DIR}")
    missing = [video.stem for video in videos if not list((ALL_FRAMES_DIR / video.stem).glob("frame_*.jpg"))]
    if missing:
        raise FileNotFoundError(
            "Native frames missing for: " + ", ".join(missing)
            + ". Run `python Workspace/extract_native_reference_frames.py` first."
        )
    for video in videos:
        slug = video.stem
        if slug in telemetry and not args.refresh:
            print(f"=== Keeping existing telemetry for {slug} (use --refresh to recompute) ===", flush=True)
            continue
        print(f"=== Analyzing all native frames for {slug} ===", flush=True)
        res = analyze_video(slug, refs_metrics)
        telemetry[slug] = res
        print(
            f"  frames={res['meta']['nb_frames']} ({res['meta']['avg_fps']}fps) | "
            f"hold={res['motion_summary']['hold_frames_pct']}% | bursts={res['motion_summary']['total_motion_bursts']} "
            f"(whip={res['motion_summary']['whip_pans_count']}) | "
            f"caps={res['caption_summary']['caption_pop_count']} (med {res['caption_summary']['hold_per_word_median_ms']}ms, "
            f"bounce={res['caption_summary']['bounce_settle_median_frames']}f) | "
            f"sync_med={res['audio_visual_sync']['motion_peaks_vs_sfx']['median_signed_offset_ms']}ms",
            flush=True
        )
        gc.collect()

    REFS_METRICS_PATH.write_text(json.dumps(refs_metrics, indent=2), encoding="utf-8")
    OUT_TELEMETRY_PATH.write_text(json.dumps(telemetry, indent=2), encoding="utf-8")
    print(f"Saved full telemetry to {OUT_TELEMETRY_PATH} and updated {REFS_METRICS_PATH}")


if __name__ == "__main__":
    main()
