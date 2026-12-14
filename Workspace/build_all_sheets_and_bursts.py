import gc
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.paths import REFERENCES_DIR, TMP_DIR, configure_temp_env  # noqa: E402
from lib.paths import WORKSPACE_DIR as ROOT_DIR  # noqa: E402

TMP_ROOT = TMP_DIR
TMP_ROOT.mkdir(parents=True, exist_ok=True)
configure_temp_env()

REFS_DIR = REFERENCES_DIR
ALL_FRAMES_DIR = REFS_DIR / "all_frames"
SHEETS_DIR = REFS_DIR / "all_frames_sheets"
BURSTS_DIR = REFS_DIR / "all_frames_bursts"
TELEMETRY_PATH = ROOT_DIR / "all_frames_telemetry.json"

# 10x10 sheet config (~1800x3464 per sheet, ~18MB RAM)
S_COLS, S_ROWS = 10, 10
S_TILE_W, S_TILE_H, S_HDR_H, S_BANNER_H = 180, 320, 20, 40

# 4x4 high-res burst strip config (~1800x3368 per strip)
B_COLS, B_ROWS = 4, 4
B_TILE_W, B_TILE_H, B_HDR_H, B_BANNER_H = 450, 800, 30, 48


def build_10x10_sheets(slug: str, frame_files: list, pts_ms: list):
    out_dir = SHEETS_DIR / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.jpg"):
        old.unlink()

    total = len(frame_files)
    per_sheet = S_COLS * S_ROWS
    num_sheets = math.ceil(total / per_sheet)
    font = ImageFont.load_default()
    sheet_paths = []

    for s_idx in range(num_sheets):
        start_i = s_idx * per_sheet
        end_i = min(total, start_i + per_sheet)
        chunk = frame_files[start_i:end_i]

        w = S_COLS * S_TILE_W
        h = S_BANNER_H + S_ROWS * (S_TILE_H + S_HDR_H)
        canvas = Image.new("RGB", (w, h), (16, 18, 22))
        draw = ImageDraw.Draw(canvas)

        t0 = pts_ms[start_i] / 1000.0
        t1 = pts_ms[end_i - 1] / 1000.0
        draw.rectangle([0, 0, w, S_BANNER_H], fill=(28, 32, 42))
        draw.text(
            (12, 12),
            f"{slug} | 10x10 Sheet {s_idx+1:03d}/{num_sheets:03d} | Frames {start_i+1:06d}-{end_i:06d} ({t0:.3f}s - {t1:.3f}s) | Total: {total}",
            fill=(242, 246, 255),
            font=font,
        )

        for k, fpath in enumerate(chunk):
            f_num = start_i + k + 1
            ts_s = pts_ms[start_i + k] / 1000.0
            r, c = divmod(k, S_COLS)
            x0 = c * S_TILE_W
            y0 = S_BANNER_H + r * (S_TILE_H + S_HDR_H)

            draw.rectangle([x0, y0, x0 + S_TILE_W - 1, y0 + S_HDR_H - 1], fill=(38, 42, 54))
            draw.text((x0 + 4, y0 + 4), f"f{f_num:05d} {ts_s:06.2f}s", fill=(235, 240, 255), font=font)

            with Image.open(fpath) as im:
                tile = im.convert("RGB").resize((S_TILE_W, S_TILE_H), Image.Resampling.BILINEAR)
                canvas.paste(tile, (x0, y0 + S_HDR_H))

            draw.rectangle([x0, y0, x0 + S_TILE_W - 1, y0 + S_HDR_H + S_TILE_H - 1], outline=(52, 56, 68), width=1)

        out_path = out_dir / f"{slug}_sheet_{s_idx+1:03d}.jpg"
        canvas.save(out_path, quality=85)
        sheet_paths.append(str(out_path))
        del canvas
    gc.collect()
    return sheet_paths


def build_4x4_bursts(slug: str, frame_files: list, pts_ms: list, burst_windows: list):
    out_dir = BURSTS_DIR / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.jpg"):
        old.unlink()

    font = ImageFont.load_default()
    burst_paths = []
    total = len(frame_files)

    for b in burst_windows:
        rank = b["burst_rank"]
        label = b["label"]
        sf = b["start_frame"]
        ef = min(total, sf + 15)
        center = b["center_frame"]

        w = B_COLS * B_TILE_W
        h = B_BANNER_H + B_ROWS * (B_TILE_H + B_HDR_H)
        canvas = Image.new("RGB", (w, h), (16, 18, 22))
        draw = ImageDraw.Draw(canvas)

        t0 = pts_ms[sf - 1]
        t1 = pts_ms[ef - 1]
        draw.rectangle([0, 0, w, B_BANNER_H], fill=(32, 36, 48))
        draw.text(
            (14, 15),
            f"{slug} | Burst #{rank:02d} [{label}] | Center f{center:06d} ({b['timestamp_ms']:.1f}ms) | Span f{sf:06d}-f{ef:06d} ({t0:.1f}ms - {t1:.1f}ms)",
            fill=(255, 248, 220),
            font=font,
        )

        for k in range(ef - sf + 1):
            f_idx = sf + k  # 1-based
            fpath = frame_files[f_idx - 1]
            t_ms = pts_ms[f_idx - 1]
            r, c = divmod(k, B_COLS)
            x0 = c * B_TILE_W
            y0 = B_BANNER_H + r * (B_TILE_H + B_HDR_H)

            is_center = (f_idx == center)
            hdr_bg = (205, 110, 20) if is_center else (44, 48, 60)
            draw.rectangle([x0, y0, x0 + B_TILE_W - 1, y0 + B_HDR_H - 1], fill=hdr_bg)
            tag = " [PEAK]" if is_center else ""
            draw.text((x0 + 8, y0 + 8), f"f{f_idx:06d}  {t_ms:08.1f} ms{tag}", fill=(255, 255, 255), font=font)

            with Image.open(fpath) as im:
                tile = im.convert("RGB").resize((B_TILE_W, B_TILE_H), Image.Resampling.LANCZOS)
                canvas.paste(tile, (x0, y0 + B_HDR_H))

            draw.rectangle([x0, y0, x0 + B_TILE_W - 1, y0 + B_HDR_H + B_TILE_H - 1], outline=(70, 75, 90), width=1)

        out_path = out_dir / f"{slug}_burst_{rank:02d}_{label}_f{center:06d}.jpg"
        canvas.save(out_path, quality=92)
        burst_paths.append(str(out_path))
        del canvas
    gc.collect()
    return burst_paths


def main():
    telemetry = json.loads(TELEMETRY_PATH.read_text(encoding="utf-8"))
    manifest = {}
    slugs = sorted(telemetry, key=lambda name: int(name.removeprefix("video")))
    for slug in slugs:
        frame_files = sorted((ALL_FRAMES_DIR / slug).glob("frame_*.jpg"))
        pts_ms = telemetry[slug]["pts_ms"]
        burst_windows = telemetry[slug]["top_10_burst_windows"]
        print(f"Building sheets & bursts for {slug} ({len(frame_files)} frames)...", flush=True)
        sheets = build_10x10_sheets(slug, frame_files, pts_ms)
        bursts = build_4x4_bursts(slug, frame_files, pts_ms, burst_windows)
        manifest[slug] = {"sheets_10x10": len(sheets), "bursts_4x4": len(bursts)}
        print(f"  -> {len(sheets)} 10x10 sheets, {len(bursts)} 4x4 bursts", flush=True)
    print("DONE:", json.dumps(manifest))


if __name__ == "__main__":
    main()
