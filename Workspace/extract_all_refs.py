import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage, signal

# Ensure temp dirs stay on E:/doordie/remotion-tmp
TMP_ROOT = Path("E:/doordie/remotion-tmp")
TMP_ROOT.mkdir(parents=True, exist_ok=True)
os.environ["TEMP"] = str(TMP_ROOT)
os.environ["TMP"] = str(TMP_ROOT)
os.environ["REMOTION_TMP"] = str(TMP_ROOT)

REFS_DIR = Path("E:/doordie/References")
OUT_FRAMES_ROOT = Path("E:/doordie/.agents/skills/cartoon-3d-short/references/frames")
OUT_SHEETS_ROOT = Path("E:/doordie/.agents/skills/cartoon-3d-short/references/sheets")
OUT_METRICS_JSON = Path("E:/doordie/Workspace/refs_metrics.json")

OUT_FRAMES_ROOT.mkdir(parents=True, exist_ok=True)
OUT_SHEETS_ROOT.mkdir(parents=True, exist_ok=True)

TILE_W = 360
TILE_H = 640
HEADER_H = 30
COLS = 5
ROWS = 4
PER_SHEET = COLS * ROWS
BANNER_H = 44


def run_cmd(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe_video(video_path: Path):
    res = run_cmd([
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames",
        "-show_entries", "format=duration",
        "-of", "json", str(video_path)
    ])
    data = json.loads(res.stdout)
    stream = data["streams"][0]
    dur = float(data["format"]["duration"])
    num, den = stream["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "r_fps": stream["r_frame_rate"],
        "fps": round(fps, 3),
        "duration_s": round(dur, 3),
    }


def extract_pass(video_path: Path, vf_expr: str, out_pattern: Path):
    cmd = [
        "ffmpeg", "-hide_banner", "-y",
        "-i", str(video_path),
        "-vf", f"{vf_expr},showinfo",
        "-fps_mode", "vfr",
        "-q:v", "2",
        str(out_pattern),
    ]
    res = run_cmd(cmd)
    if res.returncode != 0:
        if "Nothing was written into output file" in res.stderr or "received no packets" in res.stderr:
            return []
        raise RuntimeError(f"ffmpeg failed for {video_path}: {res.stderr[-800:]}")
    pts = [float(m.group(1)) for m in re.finditer(r"pts_time:([0-9]+(?:\.[0-9]+)?)", res.stderr)]
    files = sorted(out_pattern.parent.glob(out_pattern.name.replace("%05d", "*")))
    # Guard if counts ever differ slightly
    n = min(len(pts), len(files))
    return list(zip(pts[:n], files[:n]))


def build_contact_sheets(slug: str, kept_frames: list):
    total = len(kept_frames)
    num_sheets = math.ceil(total / PER_SHEET)
    sheet_paths = []
    font = ImageFont.load_default()

    for s_idx in range(num_sheets):
        chunk = kept_frames[s_idx * PER_SHEET : (s_idx + 1) * PER_SHEET]
        sheet_w = COLS * TILE_W
        sheet_h = BANNER_H + ROWS * (TILE_H + HEADER_H)
        canvas = Image.new("RGB", (sheet_w, sheet_h), (18, 18, 22))
        draw = ImageDraw.Draw(canvas)

        t_start = chunk[0]["pts"]
        t_end = chunk[-1]["pts"]
        banner_text = (
            f"{slug} | Sheet {s_idx+1:02d}/{num_sheets:02d} | "
            f"Frames {chunk[0]['idx']:03d}-{chunk[-1]['idx']:03d} "
            f"({t_start:.2f}s - {t_end:.2f}s) | Total kept: {total}"
        )
        draw.rectangle([0, 0, sheet_w, BANNER_H], fill=(28, 30, 38))
        draw.text((14, 14), banner_text, fill=(240, 244, 255), font=font)

        for k, item in enumerate(chunk):
            r = k // COLS
            c = k % COLS
            x0 = c * TILE_W
            y0 = BANNER_H + r * (TILE_H + HEADER_H)

            # Header bar
            is_cut = item["tag"] == "cut"
            hdr_bg = (195, 110, 25) if is_cut else (42, 46, 58)
            draw.rectangle([x0, y0, x0 + TILE_W - 1, y0 + HEADER_H - 1], fill=hdr_bg)
            lbl = f"#{item['idx']:03d}  {item['pts']:06.2f}s  [{item['tag'].upper()}]"
            draw.text((x0 + 8, y0 + 8), lbl, fill=(255, 255, 255), font=font)

            # Frame tile
            with Image.open(item["path"]) as im:
                tile = im.convert("RGB").resize((TILE_W, TILE_H), Image.Resampling.LANCZOS)
                canvas.paste(tile, (x0, y0 + HEADER_H))

            # Subtle border
            draw.rectangle([x0, y0, x0 + TILE_W - 1, y0 + HEADER_H + TILE_H - 1], outline=(55, 60, 72), width=1)

        out_sheet = OUT_SHEETS_ROOT / f"{slug}_sheet_{s_idx+1:02d}.jpg"
        canvas.save(out_sheet, quality=90, optimize=True)
        sheet_paths.append(str(out_sheet))
    return sheet_paths


def rgb_to_hsv_sat(arr_f):
    # arr_f in 0..1, shape (..., 3)
    cmax = arr_f.max(axis=-1)
    cmin = arr_f.min(axis=-1)
    delta = cmax - cmin
    sat = np.where(cmax > 1e-6, delta / np.maximum(cmax, 1e-6), 0.0)
    return sat, cmax


def extract_dominant_palette(rgb_samples: np.ndarray, top_k: int = 8):
    # Quantize into 16x16x16 bins (4-bit per channel -> 4096 bins), exclude near-black (<22) & near-white (>242)
    bright_mask = ~((rgb_samples.max(axis=1) < 28) | (rgb_samples.min(axis=1) > 238))
    filt = rgb_samples[bright_mask]
    if len(filt) < 100:
        filt = rgb_samples
    q = (filt // 16).astype(np.int32)
    codes = (q[:, 0] << 8) | (q[:, 1] << 4) | q[:, 2]
    uniq, counts = np.unique(codes, return_counts=True)
    order = np.argsort(-counts)

    selected = []
    total_px = float(len(filt))
    for code in uniq[order]:
        r_bin = (code >> 8) & 15
        g_bin = (code >> 4) & 15
        b_bin = code & 15
        mask = codes == code
        mean_rgb = filt[mask].mean(axis=0)
        # Merge / skip if too close in Euclidean RGB (< 38) to an already picked color
        if any(np.linalg.norm(mean_rgb - np.array(s["rgb"])) < 38.0 for s in selected):
            continue
        cnt = int(counts[uniq == code][0])
        # Count nearby pixels within radius 26 for better area share estimate
        dists = np.linalg.norm(filt[::4].astype(np.float32) - mean_rgb, axis=1)
        share = float((dists < 34.0).mean())
        rgb_int = [int(round(x)) for x in mean_rgb]
        selected.append({
            "hex": "#{:02x}{:02x}{:02x}".format(*rgb_int),
            "rgb": rgb_int,
            "approx_share_pct": round(share * 100.0, 1),
        })
        if len(selected) >= top_k:
            break
    return selected


def analyze_frames_metrics(kept_frames: list):
    all_y = []
    all_nonink_y = []
    all_sat = []
    ink_fracs = []
    palette_samples = []
    cap_row_hits = np.zeros(TILE_H, dtype=np.float64)
    cap_frame_hits = 0

    for item in kept_frames:
        with Image.open(item["path"]) as im:
            arr = np.asarray(im.convert("RGB").resize((TILE_W, TILE_H), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0

        y = 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]
        sat, val = rgb_to_hsv_sat(arr)

        # Ink detection: dark pixel surrounded within 3x3 by brighter pixels
        local_max = ndimage.maximum_filter(y, size=3)
        ink_mask = (y < 0.22) & ((local_max - y) > 0.14)
        ink_fracs.append(float(ink_mask.mean()))

        # Caption detection (white fill adjacent to dark stroke in lower/mid 40%..95%)
        white_fill = (arr[:, :, 0] > 0.84) & (arr[:, :, 1] > 0.84) & (arr[:, :, 2] > 0.84)
        dark_stroke = y < 0.22
        dark_dilated = ndimage.binary_dilation(dark_stroke, iterations=3)
        cap_px = white_fill & dark_dilated
        # Restrict to middle-lower zone (rows 40%..94%) and exclude top badges
        r_lo = int(0.40 * TILE_H)
        r_hi = int(0.94 * TILE_H)
        row_counts = cap_px.sum(axis=1)
        row_counts[:r_lo] = 0
        row_counts[r_hi:] = 0
        # A caption row has meaningful horizontal text strokes (>= 8 px)
        active_rows = row_counts >= 8
        if active_rows.sum() >= 6:
            cap_frame_hits += 1
            cap_row_hits += active_rows.astype(np.float64)

        # Exclude caption rows (55%..85% roughly) if desired, or compute full-frame + non-ink
        all_y.append(y[::2, ::2].ravel())
        non_ink_vals = y[~ink_mask]
        if len(non_ink_vals) > 0:
            all_nonink_y.append(non_ink_vals[::4])
        valid_sat = sat[val > 0.15]
        if len(valid_sat) > 0:
            all_sat.append(valid_sat[::4])

        # Sample pixels for palette
        u8 = (arr[::4, ::4] * 255.0).astype(np.uint8).reshape(-1, 3)
        palette_samples.append(u8)

    y_cat = np.concatenate(all_y)
    nonink_cat = np.concatenate(all_nonink_y)
    sat_cat = np.concatenate(all_sat)
    pal_cat = np.vstack(palette_samples)

    # Compute caption band from row frequency (>= 15% of caption-bearing frames)
    thresh = max(3.0, 0.18 * max(1, cap_frame_hits))
    band_rows = np.where(cap_row_hits >= thresh)[0]
    if len(band_rows) > 0:
        top_row = int(band_rows.min())
        bot_row = int(band_rows.max())
        top_pct = round(top_row / TILE_H * 100.0, 1)
        bot_pct = round(bot_row / TILE_H * 100.0, 1)
        from_bot_center = round((1.0 - (top_row + bot_row) / (2.0 * TILE_H)) * 100.0, 1)
        from_bot_range = [round((1.0 - bot_row / TILE_H) * 100.0, 1), round((1.0 - top_row / TILE_H) * 100.0, 1)]
    else:
        top_pct = bot_pct = from_bot_center = None
        from_bot_range = None

    return {
        "luma_p5": round(float(np.percentile(y_cat, 5)), 3),
        "luma_p25": round(float(np.percentile(y_cat, 25)), 3),
        "luma_p50_median": round(float(np.percentile(y_cat, 50)), 3),
        "luma_p75": round(float(np.percentile(y_cat, 75)), 3),
        "luma_p95_highlight": round(float(np.percentile(y_cat, 95)), 3),
        "luma_mean": round(float(y_cat.mean()), 3),
        "luma_std": round(float(y_cat.std()), 3),
        "non_ink_luma_p5": round(float(np.percentile(nonink_cat, 5)), 3),
        "ink_pixel_share_pct": round(float(np.mean(ink_fracs)) * 100.0, 2),
        "sat_mean": round(float(sat_cat.mean()), 3),
        "sat_p50": round(float(np.percentile(sat_cat, 50)), 3),
        "sat_p90": round(float(np.percentile(sat_cat, 90)), 3),
        "dominant_palette": extract_dominant_palette(pal_cat, top_k=7),
        "caption_frames_pct": round(cap_frame_hits / max(1, len(kept_frames)) * 100.0, 1),
        "caption_y_top_pct": top_pct,
        "caption_y_bot_pct": bot_pct,
        "caption_center_from_bottom_pct": from_bot_center,
        "caption_band_from_bottom_pct": from_bot_range,
    }


def analyze_audio(video_path: Path, tmp_dir: Path, duration_s: float):
    # 1. EBU R128 loudness & true peak
    res = run_cmd([
        "ffmpeg", "-hide_banner", "-i", str(video_path),
        "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"
    ])
    stderr = res.stderr
    lufs = lra = dbtp = None
    # Match Summary block at end of ebur128
    m_i = re.findall(r"I:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*LUFS", stderr)
    m_lra = re.findall(r"LRA:\s*([0-9]+(?:\.[0-9]+)?)\s*LU", stderr)
    m_pk = re.findall(r"Peak:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*dBFS", stderr)
    if m_i:
        lufs = float(m_i[-1])
    if m_lra:
        lra = float(m_lra[-1])
    if m_pk:
        dbtp = float(m_pk[-1])

    # 2. Spectral/energy onset density via 48kHz mono WAV
    wav_path = tmp_dir / "audio.wav"
    res_wav = run_cmd([
        "ffmpeg", "-hide_banner", "-y", "-i", str(video_path),
        "-vn", "-ac", "1", "-ar", "48000", str(wav_path)
    ])
    onset_count = 0
    onset_per_sec = 0.0
    if res_wav.returncode == 0 and wav_path.exists():
        data, sr = sf.read(str(wav_path), dtype="float32")
        if data.ndim > 1:
            data = data.mean(axis=1)
        # STFT spectral flux (hop 480 = 10ms, nperseg 1024) on normalized magnitude
        _, _, Zxx = signal.stft(data, fs=sr, nperseg=1024, noverlap=544)
        mag = np.abs(Zxx)
        mag_norm = mag / (np.max(mag) + 1e-9)
        log_mag = np.log1p(1000.0 * mag_norm)
        flux = np.maximum(0.0, np.diff(log_mag, axis=1)).mean(axis=0)
        hf_flux = np.maximum(0.0, np.diff(log_mag[53:, :], axis=1)).mean(axis=0)
        comb = 0.5 * flux + 0.5 * hf_flux
        base = ndimage.median_filter(comb, size=51)
        excess = np.maximum(0.0, comb - base)
        thr = float(np.percentile(excess, 75) + 1.2 * np.std(excess))
        peaks, _ = signal.find_peaks(excess, height=thr, distance=25)
        sfx_thr = float(np.percentile(excess, 85) + 2.0 * np.std(excess))
        sfx_peaks, _ = signal.find_peaks(excess, height=sfx_thr, distance=35)
        onset_count = int(len(peaks))
        onset_per_sec = round(onset_count / max(0.1, duration_s), 2)
        strong_sfx_count = int(len(sfx_peaks))
        strong_sfx_per_sec = round(strong_sfx_count / max(0.1, duration_s), 2)
    else:
        strong_sfx_count = 0
        strong_sfx_per_sec = 0.0

    return {
        "integrated_lufs": lufs,
        "lra_lu": lra,
        "true_peak_dbtp": dbtp,
        "audio_onset_count": onset_count,
        "onset_density_per_sec": onset_per_sec,
        "strong_sfx_transient_count": strong_sfx_count,
        "strong_sfx_per_sec": strong_sfx_per_sec,
    }


def main():
    videos = sorted(REFS_DIR.glob("*.mp4"))
    if not videos:
        raise FileNotFoundError(f"No MP4 files found in {REFS_DIR}")

    work_tmp = TMP_ROOT / "extract_refs_tmp"
    if work_tmp.exists():
        shutil.rmtree(work_tmp)
    work_tmp.mkdir(parents=True, exist_ok=True)

    summary = {}
    for vid in videos:
        slug = vid.stem
        print(f"=== Processing {slug} ({vid.name}) ===", flush=True)
        meta = probe_video(vid)

        vid_tmp = work_tmp / slug
        vid_tmp.mkdir(parents=True, exist_ok=True)

        # Pass A: 1 frame per second (starting at t=0)
        hz_items = extract_pass(
            vid,
            "select='isnan(prev_selected_t)+gte(t-prev_selected_t\\,1.0)'",
            vid_tmp / "hz_%05d.jpg"
        )
        # Pass B: Hard scene cuts (gt(scene,0.25))
        cut_items = extract_pass(
            vid,
            "select='gt(scene\\,0.25)'",
            vid_tmp / "cut_%05d.jpg"
        )

        # Deduplicate cuts within 0.25s of each other (keeps first frame of each cut burst)
        kept = []
        dedup_cuts = []
        for pts, fpath in cut_items:
            if not dedup_cuts or (pts - dedup_cuts[-1]["pts"]) >= 0.25:
                entry = {"pts": pts, "src": fpath, "tag": "cut"}
                dedup_cuts.append(entry)
                kept.append(entry)

        # Add 1Hz frames that are >= 0.25s away from any already-kept frame
        for pts, fpath in hz_items:
            if all(abs(pts - k["pts"]) >= 0.25 for k in kept):
                kept.append({"pts": pts, "src": fpath, "tag": "1hz"})

        kept.sort(key=lambda x: x["pts"])

        # Copy kept frames into references/frames/<slug>/
        out_frames_dir = OUT_FRAMES_ROOT / slug
        if out_frames_dir.exists():
            shutil.rmtree(out_frames_dir)
        out_frames_dir.mkdir(parents=True, exist_ok=True)

        final_kept = []
        for idx, item in enumerate(kept):
            ms = int(round(item["pts"] * 1000))
            fname = f"{slug}_f{idx:03d}_{ms:06d}ms_{item['tag']}.jpg"
            dst = out_frames_dir / fname
            shutil.copy2(item["src"], dst)
            final_kept.append({
                "idx": idx,
                "pts": item["pts"],
                "tag": item["tag"],
                "path": str(dst),
            })

        # Remove any old sheets for this slug first
        for old_s in OUT_SHEETS_ROOT.glob(f"{slug}_sheet_*.jpg"):
            old_s.unlink()

        sheet_paths = build_contact_sheets(slug, final_kept)

        # Cut timing stats
        cut_times = [c["pts"] for c in dedup_cuts]
        shot_count = len(cut_times) + 1
        boundaries = [0.0] + cut_times + [meta["duration_s"]]
        shot_durs = [round(boundaries[i + 1] - boundaries[i], 3) for i in range(len(boundaries) - 1)]

        # Also check softer scene transitions (gt(scene,0.12)) for diagnostic comparison
        soft_res = run_cmd([
            "ffmpeg", "-hide_banner", "-i", str(vid),
            "-vf", "select='gt(scene\\,0.12)',showinfo", "-f", "null", "-"
        ])
        soft_pts = [float(m.group(1)) for m in re.finditer(r"pts_time:([0-9]+(?:\.[0-9]+)?)", soft_res.stderr)]
        dedup_soft = []
        for t in soft_pts:
            if not dedup_soft or (t - dedup_soft[-1]) >= 0.25:
                dedup_soft.append(round(t, 2))

        frame_metrics = analyze_frames_metrics(final_kept)
        audio_metrics = analyze_audio(vid, vid_tmp, meta["duration_s"])

        summary[slug] = {
            "file": vid.name,
            "meta": meta,
            "extraction": {
                "raw_1hz_count": len(hz_items),
                "raw_scene_cut_count": len(cut_items),
                "dedup_scene_cut_count": len(dedup_cuts),
                "final_kept_frames": len(final_kept),
                "contact_sheet_count": len(sheet_paths),
                "sheet_paths": sheet_paths,
            },
            "editing": {
                "shot_count_scene025": shot_count,
                "avg_cut_duration_scene025_s": round(meta["duration_s"] / max(1, shot_count), 2),
                "median_cut_duration_scene025_s": round(float(np.median(shot_durs)), 2),
                "min_cut_duration_scene025_s": round(float(min(shot_durs)), 2),
                "max_cut_duration_scene025_s": round(float(max(shot_durs)), 2),
                "cut_timestamps_scene025_s": [round(t, 2) for t in cut_times],
                "dedup_cuts_scene012_count": len(dedup_soft),
                "shot_count_scene012": len(dedup_soft) + 1,
                "avg_cut_duration_scene012_s": round(meta["duration_s"] / max(1, len(dedup_soft) + 1), 2),
            },
            "visual_metrics": frame_metrics,
            "audio_metrics": audio_metrics,
        }
        print(
            f"  -> kept={len(final_kept)} frames, sheets={len(sheet_paths)}, "
            f"shots(0.25)={shot_count} (avg {summary[slug]['editing']['avg_cut_duration_scene025_s']}s), "
            f"shots(0.12)={summary[slug]['editing']['shot_count_scene012']} (avg {summary[slug]['editing']['avg_cut_duration_scene012_s']}s), "
            f"LUFS={audio_metrics['integrated_lufs']}",
            flush=True
        )
        shutil.rmtree(vid_tmp, ignore_errors=True)

    shutil.rmtree(work_tmp, ignore_errors=True)
    OUT_METRICS_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved metrics to {OUT_METRICS_JSON}")


if __name__ == "__main__":
    main()
