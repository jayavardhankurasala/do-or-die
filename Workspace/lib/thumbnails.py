"""Auto-thumbnail generator (WP17) using peak frame extraction + Chromium/TTF hook overlay."""

from __future__ import annotations

import base64
import html
import os
import shutil
import subprocess
import uuid
from pathlib import Path

from lib.paths import FONTS_DIR, TMP_DIR, configure_temp_env, find_headless_chrome

FONT_BY_LANG = {
    "en": ("MontserratThumb", "Montserrat-ExtraBold.ttf"),
    "hi": ("DevanagariThumb", "NotoSansDevanagari-ExtraBold.ttf"),
    "te": ("TeluguThumb", "NotoSansTelugu-ExtraBold.ttf"),
}


def _probe_duration_s(video_path: Path) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(video_path),
            ],
            text=True,
        ).strip()
        return max(0.0, float(out))
    except Exception:
        return 0.0


def extract_hero_frame(video_path: Path, out_jpg: Path, at_s: float | None = None) -> Path:
    """Extract a single crisp peak frame from an MP4 video using FFmpeg."""
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    dur = _probe_duration_s(video_path)
    if at_s is None:
        # Target hero cutaway / climax frame around 45% or <=13s inside the episode
        at_s = min(13.0, max(0.5, dur * 0.42)) if dur > 1.0 else 0.0
    else:
        at_s = max(0.0, min(at_s, max(0.0, dur - 0.1))) if dur > 0.2 else 0.0

    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{at_s:.3f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-q:v",
        "2",
        str(out_jpg),
    ]
    res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0 or not out_jpg.exists():
        raise RuntimeError(f"FFmpeg hero-frame extraction failed for {video_path}: {res.stderr}")
    return out_jpg


def _render_thumbnail_pillow_fallback(
    bg_path: Path | None,
    out_png: Path,
    hook_text: str,
    width: int,
    height: int,
    font_path: Path,
) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    if bg_path and bg_path.exists():
        img = Image.open(bg_path).convert("RGBA").resize((width, height))
    else:
        img = Image.new("RGBA", (width, height), (8, 22, 16, 255))

    draw = ImageDraw.Draw(img)
    font_size = 76 if width > height else 72
    try:
        font = ImageFont.truetype(str(font_path), font_size) if font_path.exists() else ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()

    # Dark vignette banner along top/lower band for high CTR contrast
    banner = Image.new("RGBA", (width, int(height * 0.28)), (4, 10, 7, 175))
    img.alpha_composite(banner, dest=(0, 0))

    text = hook_text.strip()
    bbox = draw.textbbox((0, 0), text, font=font, stroke_width=8)
    tw = bbox[2] - bbox[0]
    tx = max(32, (width - tw) // 2)
    ty = max(44, int(height * 0.07))
    draw.text((tx, ty), text, font=font, fill=(255, 255, 255, 255), stroke_width=8, stroke_fill=(11, 10, 12, 255))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out_png, format="PNG")
    return out_png


def generate_thumbnail(
    source_path: Path,
    out_png: Path,
    hook_text: str,
    *,
    lang: str = "en",
    aspect: str = "9:16",
    at_s: float | None = None,
    use_chromium: bool = True,
) -> Path:
    """Render high-CTR thumbnail PNG (`1280x720` or `1080x1920`) sequentially under TMP_DIR lock."""
    configure_temp_env()
    width, height = (1280, 720) if aspect == "16:9" else (1080, 1920)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    ff_name, font_file = FONT_BY_LANG.get(lang, FONT_BY_LANG["en"])
    font_path = FONTS_DIR / font_file
    if not font_path.exists():
        font_path = FONTS_DIR / "Montserrat-ExtraBold.ttf"

    work_id = uuid.uuid4().hex[:8]
    work_dir = TMP_DIR / f"thumb_{work_id}"
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        bg_path: Path | None = None
        if source_path.exists():
            if source_path.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm"):
                bg_path = extract_hero_frame(source_path, work_dir / "hero.jpg", at_s=at_s)
            else:
                bg_path = source_path

        chrome_exe: Path | None = None
        if use_chromium:
            try:
                chrome_exe = find_headless_chrome()
            except FileNotFoundError:
                chrome_exe = None

        if chrome_exe is None:
            return _render_thumbnail_pillow_fallback(bg_path, out_png, hook_text, width, height, font_path)

        bg_data_uri = ""
        if bg_path and bg_path.exists():
            b64 = base64.b64encode(bg_path.read_bytes()).decode("ascii")
            mime = "image/png" if bg_path.suffix.lower() == ".png" else "image/jpeg"
            bg_data_uri = f"data:{mime};base64,{b64}"

        font_uri = font_path.resolve().as_uri() if font_path.exists() else ""
        is_indic = lang in ("hi", "te")
        font_size = (88 if not is_indic else 74) if width > height else (86 if not is_indic else 70)
        pad_top = 56 if width > height else 110
        safe_hook = html.escape(hook_text.strip(), quote=False)

        html_doc = f"""<!doctype html>
<html lang="{html.escape(lang)}">
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: "{ff_name}";
    src: url("{font_uri}") format("truetype");
    font-weight: 800;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: #040a07;
    font-family: "{ff_name}", sans-serif;
  }}
  .stage {{
    position: relative;
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: radial-gradient(circle at 50% 45%, #0f291c 0%, #040a07 100%);
  }}
  .bg {{
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    filter: contrast(1.08) saturate(1.12);
  }}
  .vignette {{
    position: absolute;
    inset: 0;
    background: linear-gradient(
      to bottom,
      rgba(4, 10, 7, 0.78) 0%,
      rgba(4, 10, 7, 0.14) 36%,
      rgba(4, 10, 7, 0.08) 72%,
      rgba(4, 10, 7, 0.72) 100%
    );
    box-shadow: inset 0 0 0 8px rgba(16, 185, 129, 0.45);
  }}
  .hook-wrap {{
    position: absolute;
    top: {pad_top}px;
    left: 48px;
    right: 48px;
    text-align: center;
  }}
  .hook-text {{
    display: inline-block;
    color: #ffffff;
    font-size: {font_size}px;
    font-weight: 800;
    line-height: 1.12;
    letter-spacing: {"normal" if is_indic else "-0.02em"};
    paint-order: stroke fill;
    -webkit-text-stroke: 12px #0b0a0c;
    text-shadow: 0 6px 0 #0b0a0c, 0 14px 28px rgba(0, 0, 0, 0.85);
    text-transform: {"none" if is_indic else "uppercase"};
  }}
  .hook-accent {{
    margin: 14px auto 0;
    width: 180px;
    height: 8px;
    border-radius: 999px;
    background: linear-gradient(90deg, #10b981, #00ff88);
    border: 2px solid #0b0a0c;
  }}
</style>
</head>
<body>
  <div class="stage">
    {f'<img class="bg" src="{bg_data_uri}" />' if bg_data_uri else ''}
    <div class="vignette"></div>
    <div class="hook-wrap">
      <div class="hook-text">{safe_hook}</div>
      <div class="hook-accent"></div>
    </div>
  </div>
</body>
</html>"""

        html_path = work_dir / "thumb.html"
        html_path.write_text(html_doc, encoding="utf-8")
        profile_dir = work_dir / "chrome_profile"
        profile_dir.mkdir(parents=True, exist_ok=True)

        env = configure_temp_env(os.environ.copy())
        cmd = [
            str(chrome_exe),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--user-data-dir={profile_dir}",
            f"--window-size={width},{height}",
            f"--screenshot={out_png}",
            html_path.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=60)
        if res.returncode != 0 or not out_png.exists():
            return _render_thumbnail_pillow_fallback(bg_path, out_png, hook_text, width, height, font_path)
        return out_png
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
