#!/usr/bin/env python3
"""PIN-protected Dark Green-Space Studio UI & Mobile Companion Portal (<25 MB RAM, stdlib only)."""

from __future__ import annotations

import argparse
import datetime
import hmac
import html
import json
import math
import mimetypes
import re
import secrets
import socket
import sys
import threading
import time
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.config import ALL_LANGS, language_ui_options  # noqa: E402
from lib.jobs import JobManager  # noqa: E402
from lib.paths import DOORDIE_ROOT  # noqa: E402

STUDIO_ROOT = DOORDIE_ROOT
DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8787
MAX_POST_BYTES = 262144  # 256 KB
SESSION_TTL_S = 604800  # 7 days
MAX_FAILURES = 5
INITIAL_LOCK_S = 60
MAX_LOCK_S = 900
FAILURE_DELAY_S = 0.25

SAFE_TOKEN_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")


def load_or_create_pin(pin_file: Path, pin_digits: int = 4) -> str:
    """Load an existing valid numeric PIN from disk, or generate and persist a new one."""
    pin_file.parent.mkdir(parents=True, exist_ok=True)
    pattern = rf"\d{{{pin_digits}}}"
    if pin_file.exists():
        pin = pin_file.read_text(encoding="utf-8", errors="replace").strip()
        if re.fullmatch(pattern, pin):
            return pin
    low = 10 ** (pin_digits - 1)
    span = 9 * low
    pin = f"{secrets.randbelow(span) + low}"
    pin_file.write_text(pin + "\n", encoding="utf-8")
    return pin


def get_lan_ip() -> str:
    """Detect local LAN IP for mobile Wi-Fi access without external traffic."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def safe_child(base: Path, name: str) -> Path | None:
    """Resolve a direct child file inside base, blocking traversal, backslashes, and symlinks."""
    decoded = unquote(name)
    if not decoded or "\x00" in decoded or "/" in decoded or "\\" in decoded:
        return None
    if decoded in (".", "..") or ".." in decoded:
        return None
    base_resolved = base.resolve()
    candidate = base / decoded
    if candidate.is_symlink():
        return None
    try:
        target = candidate.resolve()
    except OSError:
        return None
    if target.parent != base_resolved or not target.is_file():
        return None
    return target


def parse_range_header(rng: str | None, size: int) -> tuple[int, int, int]:
    """Parse RFC 7233 single byte Range header -> (http_status, start, end)."""
    if not rng:
        return (200, 0, max(0, size - 1))
    val = rng.strip()
    if not val.startswith("bytes="):
        return (416, 0, 0)
    if size <= 0:
        return (416, 0, 0)
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", val)
    if not m:
        return (416, 0, 0)
    start_s, end_s = m.groups()
    if not start_s and not end_s:
        return (416, 0, 0)
    if not start_s:
        suffix = int(end_s)
        if suffix <= 0:
            return (416, 0, 0)
        start = max(0, size - suffix)
        return (206, start, size - 1)
    start = int(start_s)
    end = min(size - 1, int(end_s)) if end_s else size - 1
    if start >= size or start > end:
        return (416, 0, 0)
    return (206, start, end)


def unique_input_path(inputs_dir: Path, slug: str) -> Path:
    """Return a non-colliding .md path in inputs_dir (slug.md, slug_2.md, slug_3.md, ...)."""
    inputs_dir.mkdir(parents=True, exist_ok=True)
    candidate = inputs_dir / f"{slug}.md"
    if not candidate.exists():
        return candidate
    idx = 2
    while True:
        candidate = inputs_dir / f"{slug}_{idx}.md"
        if not candidate.exists():
            return candidate
        idx += 1


def _split_export_slug_lang(stem: str) -> tuple[str, str]:
    if "_" in stem:
        base, maybe_lang = stem.rsplit("_", 1)
        if maybe_lang in ALL_LANGS and base:
            return base, maybe_lang
    return stem, "en"


def list_dir_meta(directory: Path, exts: tuple[str, ...]) -> list[dict]:
    """List matching files inside directory sorted newest-first, enriching videos with thumbnail metadata."""
    if not directory.exists():
        return []
    items = []
    for p in sorted(directory.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in exts:
            st = p.stat()
            slug, lang = _split_export_slug_lang(p.stem)
            thumb_file = directory / f"{p.stem}_thumb.png"
            thumb_name = thumb_file.name if (thumb_file.is_file() and not thumb_file.is_symlink()) else None
            items.append({
                "name": p.name,
                "stem": p.stem,
                "slug": slug,
                "lang": lang,
                "thumb": thumb_name,
                "size_mb": round(st.st_size / (1024 * 1024), 2),
                "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
    return items


def load_export_metadata(workspace_dir: Path, slug: str, lang: str) -> dict | None:
    """Safely load copyable YouTube + Instagram metadata for `<slug>/<lang>` without traversal."""
    if not SAFE_TOKEN_RE.fullmatch(slug) or lang not in ALL_LANGS:
        return None
    ws_resolved = workspace_dir.resolve()
    ep_dir = workspace_dir / slug
    meta_path = safe_child(ep_dir, f"metadata_{lang}.json")
    raw: dict = {}
    if meta_path is not None and meta_path.resolve().parent.parent == ws_resolved:
        try:
            raw = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            raw = {}

    readable_title = slug.replace("_", " ").strip().title()
    title = str(raw.get("title") or f"{readable_title} #Shorts")[:100]
    description = str(
        raw.get("description") or f"3D animated explainer: {readable_title}. #Shorts #ScienceAnimation"
    )
    tags_list = raw.get("tags") if isinstance(raw.get("tags"), list) else [readable_title, "Shorts", "3DAnimation"]
    tags = [str(t).strip() for t in tags_list if str(t).strip()]
    tags_csv = ", ".join(tags)[:500]
    ig_caption = str(raw.get("instagram_caption") or f"{title}\n\n#Shorts #Reels #3DAnimation")

    return {
        "ok": True,
        "slug": slug,
        "lang": lang,
        "source_exists": meta_path is not None,
        "title": title,
        "description": description,
        "tags": tags,
        "tags_csv": tags_csv,
        "instagram_caption": ig_caption,
    }


def read_log_text(log_file: Path) -> str:
    """Read tail of automation_log.md safely."""
    if log_file.exists():
        return log_file.read_text(encoding="utf-8", errors="replace")[-8000:]
    return "No runs logged yet (Workspace/automation_log.md will appear after the first /automation run)."


def render_login_html(pin_digits: int = 4, err: str = "") -> bytes:
    """Render Dark Green-Space PIN unlock screen."""
    err_html = f'<div class="err">{html.escape(err)}</div>' if err else ""
    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>DoOrDie Studio · Unlock</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
    background:
      radial-gradient(circle at 20% 20%, rgba(16,185,129,0.16), transparent 45%),
      radial-gradient(circle at 80% 80%, rgba(0,255,136,0.10), transparent 45%),
      #040a07;
    color:#ecfdf5;
    min-height:100vh;
    display:flex;
    align-items:center;
    justify-content:center;
    padding:20px;
  }}
  .card{{
    width:100%;
    max-width:390px;
    background:rgba(10,22,16,0.92);
    border:1.5px solid rgba(16,185,129,0.38);
    border-radius:22px;
    padding:30px 24px;
    text-align:center;
    box-shadow:0 24px 60px rgba(0,0,0,0.65),0 0 36px rgba(16,185,129,0.12);
  }}
  .badge{{
    display:inline-block;
    font-size:11px;
    font-weight:700;
    letter-spacing:0.12em;
    text-transform:uppercase;
    color:#00ff88;
    background:rgba(16,185,129,0.14);
    border:1px solid rgba(0,255,136,0.3);
    border-radius:999px;
    padding:4px 12px;
    margin-bottom:12px;
  }}
  h1{{font-size:24px;margin-bottom:6px;color:#ecfdf5;letter-spacing:-0.02em}}
  p{{font-size:13px;color:#86efac;opacity:0.78;margin-bottom:22px}}
  input{{
    width:100%;
    font-size:28px;
    letter-spacing:14px;
    text-align:center;
    padding:14px;
    border-radius:14px;
    border:1.5px solid rgba(16,185,129,0.35);
    background:#040a07;
    color:#00ff88;
    margin-bottom:16px;
    outline:none;
  }}
  input:focus{{border-color:#00ff88;box-shadow:0 0 0 3px rgba(0,255,136,0.18)}}
  button{{
    width:100%;
    padding:14px;
    font-size:15px;
    font-weight:800;
    border:none;
    border-radius:14px;
    background:linear-gradient(135deg,#10b981,#00ff88);
    color:#03150d;
    cursor:pointer;
    letter-spacing:0.02em;
  }}
  .err{{background:rgba(127,29,29,0.85);border:1px solid #f87171;color:#fecaca;padding:10px;border-radius:12px;margin-bottom:16px;font-size:13px}}
</style>
</head>
<body>
  <form class="card" method="POST" action="/login">
    <div class="badge">DoOrDie Studio v3.1</div>
    <h1>Control Console</h1>
    <p>Enter {pin_digits}-digit PIN to unlock mobile &amp; desktop deck</p>
    {err_html}
    <input type="password" name="pin" inputmode="numeric" pattern="[0-9]{{{pin_digits}}}" maxlength="{pin_digits}" placeholder="••••" required autofocus>
    <button type="submit">Unlock Studio</button>
  </form>
</body>
</html>"""
    return body.encode("utf-8")


def render_app_html(lan_url: str, script_nonce: str) -> bytes:
    """Render authenticated Dark Green-Space Studio UI with strict CSP script nonce."""
    lang_options_html = []
    for opt in language_ui_options():
        code = html.escape(str(opt["code"]))
        label = html.escape(str(opt["label"]))
        badge = html.escape(str(opt["badge"]))
        checked = " checked" if opt["enabled"] else ""
        badge_cls = "chip-active" if opt["enabled"] else "chip-beta"
        lang_options_html.append(
            f'<label class="lang-chip">'
            f'<input type="checkbox" name="lang" value="{code}"{checked}>'
            f'<span class="lang-name">{label}</span>'
            f'<span class="chip-badge {badge_cls}">{badge}</span>'
            f"</label>"
        )
    langs_block = "\n            ".join(lang_options_html)

    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DoOrDie Green-Space Studio</title>
<style>
  :root{{
    --bg:#040a07;
    --panel:rgba(10,22,16,0.88);
    --panel-alt:#07110c;
    --border:rgba(16,185,129,0.26);
    --border-strong:rgba(0,255,136,0.52);
    --emerald:#10b981;
    --neon:#00ff88;
    --text:#ecfdf5;
    --muted:#86b99f;
    --warn:#fbbf24;
  }}
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
    background:
      radial-gradient(circle at 15% 12%, rgba(16,185,129,0.18), transparent 38%),
      radial-gradient(circle at 86% 18%, rgba(0,255,136,0.10), transparent 34%),
      linear-gradient(rgba(16,185,129,0.04) 1px, transparent 1px),
      linear-gradient(90deg, rgba(16,185,129,0.04) 1px, transparent 1px),
      var(--bg);
    background-size:100% 100%, 100% 100%, 42px 42px, 42px 42px, 100% 100%;
    color:var(--text);
    min-height:100vh;
    padding:16px;
  }}
  .shell{{max-width:1280px;margin:0 auto}}
  .topbar{{
    display:flex;
    flex-wrap:wrap;
    justify-content:space-between;
    align-items:center;
    gap:12px;
    padding:12px 18px;
    background:var(--panel);
    border:1px solid var(--border);
    border-radius:18px;
    margin-bottom:16px;
    backdrop-filter:blur(10px);
  }}
  .brand{{display:flex;align-items:center;gap:12px}}
  .orb{{
    width:12px;
    height:12px;
    border-radius:999px;
    background:var(--neon);
    box-shadow:0 0 12px var(--neon);
    animation:pulseOrb 2.2s ease-in-out infinite;
  }}
  @keyframes pulseOrb{{0%,100%{{opacity:1;transform:scale(1)}}50%{{opacity:.55;transform:scale(.82)}}}}
  .brand h1{{font-size:19px;font-weight:800;letter-spacing:-0.01em;color:var(--text)}}
  .brand-sub{{font-size:12px;color:var(--muted)}}
  .top-actions{{display:flex;align-items:center;gap:8px}}
  .pill{{
    font-size:12px;
    font-weight:700;
    color:var(--neon);
    background:rgba(16,185,129,0.12);
    border:1px solid var(--border);
    padding:6px 12px;
    border-radius:999px;
    text-decoration:none;
  }}
  .studio-grid{{
    display:grid;
    grid-template-columns:1fr;
    gap:16px;
    align-items:start;
  }}
  @media(min-width:920px){{
    .studio-grid{{grid-template-columns:minmax(340px,420px) 1fr}}
  }}
  .card{{
    background:var(--panel);
    border:1px solid var(--border);
    border-radius:18px;
    padding:18px;
    margin-bottom:16px;
    box-shadow:0 16px 40px rgba(0,0,0,0.42);
  }}
  .card h2{{
    font-size:13px;
    text-transform:uppercase;
    letter-spacing:0.10em;
    color:var(--neon);
    margin-bottom:12px;
    display:flex;
    align-items:center;
    justify-content:space-between;
  }}
  .field-label{{display:block;font-size:12px;font-weight:700;color:var(--muted);margin-bottom:6px;margin-top:10px}}
  input[type="text"],textarea{{
    width:100%;
    background:var(--panel-alt);
    color:var(--text);
    border:1px solid var(--border);
    border-radius:12px;
    padding:10px 12px;
    font-size:14px;
    font-family:inherit;
    outline:none;
  }}
  input[type="text"]:focus,textarea:focus{{border-color:var(--border-strong);box-shadow:0 0 0 3px rgba(0,255,136,0.12)}}
  textarea{{min-height:118px;resize:vertical;line-height:1.45}}
  .lang-grid{{display:flex;flex-direction:column;gap:8px;margin-top:4px}}
  .lang-chip{{
    display:flex;
    align-items:center;
    gap:10px;
    background:var(--panel-alt);
    border:1px solid var(--border);
    border-radius:12px;
    padding:9px 12px;
    cursor:pointer;
    font-size:14px;
  }}
  .lang-chip input{{accent-color:var(--neon);width:16px;height:16px}}
  .lang-name{{font-weight:700;flex:1}}
  .chip-badge{{font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px}}
  .chip-active{{background:rgba(16,185,129,0.20);color:var(--neon);border:1px solid rgba(0,255,136,0.35)}}
  .chip-beta{{background:rgba(251,191,36,0.12);color:var(--warn);border:1px solid rgba(251,191,36,0.32)}}
  .seg-row{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:4px}}
  .seg-opt{{
    display:flex;
    align-items:center;
    justify-content:center;
    gap:6px;
    background:var(--panel-alt);
    border:1px solid var(--border);
    border-radius:11px;
    padding:9px 8px;
    font-size:13px;
    font-weight:700;
    cursor:pointer;
  }}
  .seg-opt input{{accent-color:var(--neon)}}
  .btn-row{{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}}
  .btn{{
    display:inline-flex;
    align-items:center;
    justify-content:center;
    gap:6px;
    padding:10px 14px;
    border-radius:11px;
    font-weight:800;
    font-size:13px;
    text-decoration:none;
    border:1px solid transparent;
    cursor:pointer;
  }}
  .btn-primary{{
    flex:1;
    background:linear-gradient(135deg,#10b981,#00ff88);
    color:#03150d;
    padding:12px 16px;
    font-size:14px;
  }}
  .btn-ghost{{background:rgba(16,185,129,0.10);color:var(--text);border-color:var(--border)}}
  .btn-dl{{background:var(--emerald);color:#03150d}}
  .btn-thumb{{background:rgba(0,255,136,0.14);color:var(--neon);border-color:var(--border)}}
  .btn-arrow{{background:var(--panel-alt);color:var(--neon);border-color:var(--border);min-width:38px}}
  .btn-copy{{background:rgba(16,185,129,0.16);color:var(--neon);border-color:var(--border);padding:5px 10px;font-size:12px}}
  .msg{{font-size:13px;color:var(--neon);margin-top:10px;min-height:18px}}

  /* Progress Dial */
  .monitor-top{{display:flex;align-items:center;gap:16px;flex-wrap:wrap}}
  .gauge-wrap{{position:relative;width:86px;height:86px;flex-shrink:0}}
  .gauge-svg{{width:86px;height:86px;transform:rotate(-90deg)}}
  .gauge-track{{fill:none;stroke:rgba(16,185,129,0.18);stroke-width:8}}
  .gauge-arc{{fill:none;stroke:var(--neon);stroke-width:8;stroke-linecap:round;transition:stroke-dashoffset 0.35s ease}}
  .gauge-pct{{
    position:absolute;
    inset:0;
    display:flex;
    align-items:center;
    justify-content:center;
    font-weight:800;
    font-size:18px;
    color:var(--neon);
  }}
  .monitor-meta{{flex:1;min-width:200px}}
  .stage-line{{font-size:15px;font-weight:800;color:var(--text);margin-bottom:4px}}
  .sub-line{{font-size:12px;color:var(--muted);margin-bottom:8px}}
  .bar-bg{{width:100%;height:8px;background:var(--panel-alt);border-radius:999px;overflow:hidden;border:1px solid var(--border)}}
  .bar-fill{{height:100%;width:0%;background:linear-gradient(90deg,#10b981,#00ff88);transition:width 0.35s ease}}
  pre{{
    margin-top:12px;
    background:#030805;
    border:1px solid var(--border);
    border-radius:12px;
    padding:10px;
    font-size:11.5px;
    line-height:1.45;
    white-space:pre-wrap;
    word-break:break-word;
    max-height:180px;
    overflow:auto;
    color:#a7f3d0;
  }}

  /* Player & Export Cards */
  video{{width:100%;max-height:56vh;border-radius:14px;background:#000;margin-bottom:12px;display:none;border:1px solid var(--border)}}
  .export-card{{
    background:var(--panel-alt);
    border:1px solid var(--border);
    border-radius:14px;
    padding:12px;
    margin-bottom:10px;
  }}
  .export-top{{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}}
  .export-left{{display:flex;align-items:center;gap:12px;min-width:200px;flex:1}}
  .thumb-box{{
    width:68px;
    height:68px;
    border-radius:10px;
    overflow:hidden;
    background:#04120b;
    border:1px solid var(--border);
    flex-shrink:0;
    display:flex;
    align-items:center;
    justify-content:center;
    font-size:11px;
    color:var(--muted);
    font-weight:700;
  }}
  .thumb-box img{{width:100%;height:100%;object-fit:cover;display:block}}
  .export-title{{font-size:14px;font-weight:800;color:var(--text);word-break:break-word}}
  .export-sub{{font-size:12px;color:var(--muted);margin-top:3px}}
  .export-actions{{display:flex;flex-wrap:wrap;gap:6px;align-items:center}}
  .drawer{{
    margin-top:12px;
    padding-top:12px;
    border-top:1px solid var(--border);
    display:none;
    grid-template-columns:1fr;
    gap:10px;
  }}
  .drawer.open{{display:grid}}
  @media(min-width:700px){{.drawer.open{{grid-template-columns:1fr 1fr}}}}
  .meta-box{{
    background:#040b07;
    border:1px solid var(--border);
    border-radius:11px;
    padding:10px;
  }}
  .meta-head{{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px}}
  .meta-label{{font-size:11.5px;font-weight:800;text-transform:uppercase;letter-spacing:0.06em;color:var(--neon)}}
  .meta-count{{font-size:11px;color:var(--muted)}}
  .meta-val{{
    width:100%;
    background:#020604;
    border:1px solid rgba(16,185,129,0.20);
    color:var(--text);
    border-radius:8px;
    padding:7px 9px;
    font-size:12.5px;
    line-height:1.4;
    font-family:inherit;
    min-height:84px;
    resize:vertical;
  }}
  .meta-val.short{{min-height:42px}}
  .input-row{{display:flex;justify-content:space-between;gap:8px;padding:7px 0;border-bottom:1px solid rgba(16,185,129,0.14);font-size:13px}}
  .input-row:last-child{{border-bottom:none}}
</style>
</head>
<body>
<div class="shell">
  <header class="topbar">
    <div class="brand">
      <div class="orb"></div>
      <div>
        <h1>DoOrDie Green-Space Studio</h1>
        <div class="brand-sub">{html.escape(lan_url)} · 8 GB Single-Render Mutex Active</div>
      </div>
    </div>
    <div class="top-actions">
      <span class="pill" id="refreshTime">Syncing...</span>
      <a class="pill" href="/logout">Lock</a>
    </div>
  </header>

  <main class="studio-grid">
    <!-- Left Column: Studio Controls -->
    <div>
      <section class="card">
        <h2>Studio Controls</h2>
        <form id="generateForm">
          <label class="field-label" for="slugInput">Episode Slug (optional)</label>
          <input type="text" id="slugInput" placeholder="e.g. mariana_bedroom">

          <label class="field-label" for="scriptInput">Script / Retention Topic</label>
          <textarea id="scriptInput" placeholder="Paste full narration script or topic hook..." required></textarea>

          <label class="field-label" for="hookInput">Thumbnail Hook Overlay (2-4 words, optional)</label>
          <input type="text" id="hookInput" placeholder="e.g. 11,000M ABYSS!">

          <label class="field-label">Languages</label>
          <div class="lang-grid">
            {langs_block}
          </div>

          <label class="field-label">Resolution</label>
          <div class="seg-row">
            <label class="seg-opt"><input type="radio" name="resolution" value="720p" checked> 720p (Fast)</label>
            <label class="seg-opt"><input type="radio" name="resolution" value="1080p"> 1080p (HD)</label>
          </div>

          <label class="field-label">Aspect Ratio</label>
          <div class="seg-row">
            <label class="seg-opt"><input type="radio" name="aspect" value="9:16" checked> 9:16 (Shorts / Reels)</label>
            <label class="seg-opt"><input type="radio" name="aspect" value="16:9"> 16:9 (YouTube Wide)</label>
          </div>

          <div class="btn-row">
            <button class="btn btn-primary" type="submit" id="generateBtn">Generate Video</button>
            <button class="btn btn-ghost" type="button" id="dropOnlyBtn">Queue Only</button>
          </div>
          <div class="msg" id="dropMsg"></div>
        </form>
      </section>

      <section class="card">
        <h2>Queued Inputs</h2>
        <div id="inputsList" class="brand-sub">Loading...</div>
      </section>
    </div>

    <!-- Right Column: Live Progress + Preview + Expandable Exports -->
    <div>
      <section class="card">
        <h2>Live Render Progress <span class="brand-sub" id="jobIdLabel">Idle</span></h2>
        <div class="monitor-top">
          <div class="gauge-wrap">
            <svg class="gauge-svg" viewBox="0 0 86 86">
              <circle class="gauge-track" cx="43" cy="43" r="35"></circle>
              <circle class="gauge-arc" id="gaugeArc" cx="43" cy="43" r="35" stroke-dasharray="219.9" stroke-dashoffset="219.9"></circle>
            </svg>
            <div class="gauge-pct" id="gaugePct">0%</div>
          </div>
          <div class="monitor-meta">
            <div class="stage-line" id="jobStage">Ready · Waiting for job</div>
            <div class="sub-line" id="jobMeta">Sequential 1-job queue preserves 8 GB RAM</div>
            <div class="bar-bg"><div class="bar-fill" id="jobBar"></div></div>
          </div>
        </div>
        <pre id="jobLogBox">No active render job.</pre>
      </section>

      <section class="card">
        <h2>Exports, Thumbnails &amp; Copyable Metadata</h2>
        <video id="player" controls playsinline preload="metadata"></video>
        <div id="exportsList" class="brand-sub">Loading exports...</div>
      </section>

      <section class="card">
        <h2>Automation Log</h2>
        <pre id="logBox">Loading...</pre>
      </section>
    </div>
  </main>
</div>

<script nonce="{html.escape(script_nonce)}">
const esc = s => String(s).replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
const CIRC = 219.9;
let activeJobId = null;
const openDrawers = new Set();
const metaCache = new Map();

function setProgress(pct, stage, metaText, jobId, logs) {{
  const clamped = Math.max(0, Math.min(100, Number(pct) || 0));
  document.getElementById("gaugePct").textContent = clamped + "%";
  document.getElementById("gaugeArc").style.strokeDashoffset = String(CIRC * (1 - clamped / 100));
  document.getElementById("jobBar").style.width = clamped + "%";
  document.getElementById("jobStage").textContent = stage || "Ready";
  document.getElementById("jobMeta").textContent = metaText || "Sequential 1-job queue active";
  document.getElementById("jobIdLabel").textContent = jobId || "Idle";
  if (Array.isArray(logs)) {{
    document.getElementById("jobLogBox").textContent = logs.length ? logs.join("\\n") : "Waiting for output...";
  }}
}}

async function copyTextSafe(text, btn) {{
  let ok = false;
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    try {{
      await navigator.clipboard.writeText(text);
      ok = true;
    }} catch (e) {{
      ok = false;
    }}
  }}
  if (!ok) {{
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.left = "-9999px";
    ta.style.top = "0";
    document.body.appendChild(ta);
    ta.select();
    try {{
      ok = document.execCommand("copy");
    }} catch (e) {{
      ok = false;
    }}
    document.body.removeChild(ta);
  }}
  if (btn) {{
    const prev = btn.textContent;
    btn.textContent = ok ? "Copied \u2713" : "Select & Copy";
    setTimeout(() => {{ btn.textContent = prev; }}, 1600);
  }}
}}

async function loadDrawerMetadata(slug, lang, drawerEl) {{
  const key = slug + ":" + lang;
  let meta = metaCache.get(key);
  if (!meta) {{
    drawerEl.innerHTML = '<div class="brand-sub">Loading metadata...</div>';
    const r = await fetch("/api/metadata/" + encodeURIComponent(slug) + "/" + encodeURIComponent(lang));
    if (r.status === 401) {{ location.reload(); return; }}
    meta = await r.json();
    if (meta && meta.ok) metaCache.set(key, meta);
  }}
  if (!meta || !meta.ok) {{
    drawerEl.innerHTML = '<div class="brand-sub">Metadata unavailable.</div>';
    return;
  }}
  const boxes = [
    {{ id: "title", label: "Title", val: meta.title || "", count: (meta.title || "").length + "/100 chars", short: true }},
    {{ id: "desc", label: "YouTube Description", val: meta.description || "", count: (meta.description || "").length + " chars", short: false }},
    {{ id: "tags", label: "YouTube Tags", val: meta.tags_csv || "", count: (meta.tags_csv || "").length + "/500 chars", short: true }},
    {{ id: "ig", label: "Instagram Caption & Hashtags", val: meta.instagram_caption || "", count: (meta.instagram_caption || "").length + " chars", short: false }}
  ];
  drawerEl.innerHTML = boxes.map((b, idx) => `
    <div class="meta-box">
      <div class="meta-head">
        <div>
          <div class="meta-label">${{esc(b.label)}}</div>
          <div class="meta-count">${{esc(b.count)}}</div>
        </div>
        <button class="btn btn-copy" type="button" data-copy-box="${{idx}}">Copy</button>
      </div>
      <textarea class="meta-val ${{b.short ? "short" : ""}}" readonly>${{esc(b.val)}}</textarea>
    </div>
  `).join("");
}}

function previewVid(name) {{
  const v = document.getElementById("player");
  v.style.display = "block";
  v.src = "/media/" + encodeURIComponent(name);
  v.play().catch(() => {{}});
}}

document.getElementById("exportsList").addEventListener("click", async (e) => {{
  const copyBtn = e.target.closest("[data-copy-box]");
  if (copyBtn) {{
    const box = copyBtn.closest(".meta-box");
    const ta = box ? box.querySelector("textarea") : null;
    if (ta) await copyTextSafe(ta.value, copyBtn);
    return;
  }}
  const playBtn = e.target.closest("[data-play-name]");
  if (playBtn) {{
    previewVid(playBtn.dataset.playName);
    return;
  }}
  const arrowBtn = e.target.closest("[data-toggle-drawer]");
  if (arrowBtn) {{
    const card = arrowBtn.closest(".export-card");
    const name = arrowBtn.dataset.toggleDrawer;
    const slug = arrowBtn.dataset.slug;
    const lang = arrowBtn.dataset.lang;
    const drawer = card ? card.querySelector(".drawer") : null;
    if (!drawer) return;
    if (openDrawers.has(name)) {{
      openDrawers.delete(name);
      drawer.classList.remove("open");
      arrowBtn.textContent = "\u25b8";
      arrowBtn.setAttribute("aria-expanded", "false");
    }} else {{
      openDrawers.add(name);
      drawer.classList.add("open");
      arrowBtn.textContent = "\u25be";
      arrowBtn.setAttribute("aria-expanded", "true");
      await loadDrawerMetadata(slug, lang, drawer);
    }}
  }}
}});

async function pollJob() {{
  try {{
    const url = activeJobId ? ("/api/jobs/" + encodeURIComponent(activeJobId)) : "/api/jobs";
    const r = await fetch(url);
    if (r.status === 401) {{ location.reload(); return; }}
    const d = await r.json();
    const job = activeJobId ? d.job : (Array.isArray(d.jobs) && d.jobs.length ? d.jobs[0] : null);
    if (!job) return;
    activeJobId = job.job_id;
    const meta = `${{(job.langs || []).join(",").toUpperCase()}} · ${{job.resolution || "720p"}} · ${{job.aspect || "9:16"}} · ${{job.state}}`;
    setProgress(job.progress, job.stage, meta, job.job_id, job.logs);
    if (job.state === "completed") {{
      refreshStatus();
    }}
  }} catch (e) {{}}
}}

async function refreshStatus() {{
  try {{
    const r = await fetch("/api/status");
    if (r.status === 401) {{ location.reload(); return; }}
    const d = await r.json();
    document.getElementById("refreshTime").textContent = "Updated " + d.updated_at;
    document.getElementById("logBox").textContent = d.log;
    const container = document.getElementById("exportsList");
    if (!d.exports.length) {{
      container.innerHTML = '<div class="brand-sub">No .mp4 files in Exports/ yet.</div>';
    }} else {{
      container.innerHTML = d.exports.map(f => {{
        const isOpen = openDrawers.has(f.name);
        const thumbHtml = f.thumb
          ? `<img src="/thumb/${{encodeURIComponent(f.thumb)}}" alt="${{esc(f.name)}} thumbnail">`
          : `<span>${{esc((f.lang || "EN").toUpperCase())}}</span>`;
        const thumbDl = f.thumb
          ? `<a class="btn btn-thumb" href="/download/${{encodeURIComponent(f.thumb)}}">Download Thumbnail</a>`
          : "";
        return `<div class="export-card">
          <div class="export-top">
            <div class="export-left">
              <div class="thumb-box">${{thumbHtml}}</div>
              <div>
                <div class="export-title">${{esc(f.name)}}</div>
                <div class="export-sub">${{esc((f.lang || "en").toUpperCase())}} · ${{f.size_mb}} MB · ${{esc(f.mtime)}}</div>
              </div>
            </div>
            <div class="export-actions">
              <button class="btn btn-ghost" type="button" data-play-name="${{esc(f.name)}}">Play</button>
              <a class="btn btn-dl" href="/download/${{encodeURIComponent(f.name)}}">Download MP4</a>
              ${{thumbDl}}
              <button class="btn btn-arrow" type="button" aria-expanded="${{isOpen ? "true" : "false"}}" data-toggle-drawer="${{esc(f.name)}}" data-slug="${{esc(f.slug)}}" data-lang="${{esc(f.lang)}}">${{isOpen ? "\u25be" : "\u25b8"}}</button>
            </div>
          </div>
          <div class="drawer${{isOpen ? " open" : ""}}"></div>
        </div>`;
      }}).join("");
      for (const name of openDrawers) {{
        const btn = container.querySelector(`[data-toggle-drawer="${{CSS.escape(name)}}"]`);
        if (btn) {{
          const card = btn.closest(".export-card");
          const drawer = card ? card.querySelector(".drawer") : null;
          if (drawer) loadDrawerMetadata(btn.dataset.slug, btn.dataset.lang, drawer);
        }}
      }}
    }}
    document.getElementById("inputsList").innerHTML = d.inputs.length ? d.inputs.map(f =>
      `<div class="input-row"><b>${{esc(f.name)}}</b><span class="brand-sub">${{esc(f.mtime)}}</span></div>`
    ).join("") : '<div class="brand-sub">Inputs/ queue is empty.</div>';
  }} catch (e) {{}}
}}

document.getElementById("generateForm").addEventListener("submit", async (e) => {{
  e.preventDefault();
  const slug = document.getElementById("slugInput").value.trim();
  const script = document.getElementById("scriptInput").value.trim();
  const hook_text = document.getElementById("hookInput").value.trim();
  const langs = Array.from(document.querySelectorAll('input[name="lang"]:checked')).map(el => el.value);
  const resEl = document.querySelector('input[name="resolution"]:checked');
  const aspEl = document.querySelector('input[name="aspect"]:checked');
  const resolution = resEl ? resEl.value : "720p";
  const aspect = aspEl ? aspEl.value : "9:16";
  const msgEl = document.getElementById("dropMsg");
  if (!script) return;
  const r = await fetch("/api/jobs", {{
    method: "POST",
    headers: {{"Content-Type": "application/json"}},
    body: JSON.stringify({{slug, script, hook_text, langs, resolution, aspect}})
  }});
  const res = await r.json();
  if (res.ok && res.job) {{
    activeJobId = res.job.job_id;
    msgEl.textContent = "Queued render job: " + res.job.job_id;
    setProgress(res.job.progress, res.job.stage, "Queued sequentially", res.job.job_id, res.job.logs);
    refreshStatus();
    pollJob();
  }} else {{
    msgEl.textContent = "Error: " + (res.error || "Failed to queue job");
  }}
}});

document.getElementById("dropOnlyBtn").addEventListener("click", async () => {{
  const slug = document.getElementById("slugInput").value.trim();
  const text = document.getElementById("scriptInput").value.trim();
  const msgEl = document.getElementById("dropMsg");
  if (!text) return;
  const r = await fetch("/api/drop", {{
    method: "POST",
    headers: {{"Content-Type": "application/json"}},
    body: JSON.stringify({{slug, text}})
  }});
  const res = await r.json();
  msgEl.textContent = res.ok ? ("Saved: " + res.file) : ("Error: " + res.error);
  if (res.ok) refreshStatus();
}});

refreshStatus();
pollJob();
setInterval(pollJob, 1500);
setInterval(refreshStatus, 6000);
</script>
</body>
</html>"""
    return body.encode("utf-8")


class PortalServer(ThreadingHTTPServer):
    """HTTP server holding isolated per-instance paths, sessions, single-worker jobs, and rate limiter."""

    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        RequestHandlerClass,
        studio_root: Path,
        pin_digits: int = 4,
        failure_delay_s: float = FAILURE_DELAY_S,
        job_runner=None,
    ):
        self.studio_root = studio_root
        self.workspace_dir = studio_root / "Workspace"
        self.inputs_dir = studio_root / "Inputs"
        self.exports_dir = studio_root / "Exports"
        self.log_file = self.workspace_dir / "automation_log.md"
        self.pin_file = self.workspace_dir / ".portal_pin"
        self.pin_digits = pin_digits
        self.portal_pin = load_or_create_pin(self.pin_file, pin_digits=pin_digits)
        self.failure_delay_s = failure_delay_s
        self.auth_lock = threading.Lock()
        self.sessions: dict[bytes, float] = {}
        self.failed_ips: dict[str, dict[str, float]] = {}
        self.jobs = JobManager(studio_root, runner=job_runner)
        super().__init__(server_address, RequestHandlerClass)

    def server_close(self) -> None:
        try:
            self.jobs.shutdown(timeout=1.5)
        finally:
            super().server_close()

    def create_session(self) -> str:
        """Issue a random server-side session token valid for 7 days."""
        token = secrets.token_urlsafe(32)
        tok_b = token.encode("utf-8")
        now = time.time()
        with self.auth_lock:
            expired = [k for k, exp in self.sessions.items() if exp <= now]
            for k in expired:
                del self.sessions[k]
            self.sessions[tok_b] = now + SESSION_TTL_S
        return token

    def validate_session(self, raw_token: str) -> bool:
        """Validate cookie token against active non-expired server sessions using constant-time byte compare."""
        try:
            cand = raw_token.encode("utf-8")
        except UnicodeEncodeError:
            return False
        now = time.time()
        with self.auth_lock:
            expired = [k for k, exp in self.sessions.items() if exp <= now]
            for k in expired:
                del self.sessions[k]
            matched = False
            for tok_b in self.sessions:
                if hmac.compare_digest(cand, tok_b):
                    matched = True
            return matched

    def revoke_session(self, raw_token: str) -> None:
        """Invalidate session token server-side on logout."""
        if not raw_token:
            return
        cand = raw_token.encode("utf-8", errors="ignore")
        with self.auth_lock:
            to_del = [k for k in self.sessions if hmac.compare_digest(cand, k)]
            for k in to_del:
                del self.sessions[k]

    def check_ip_lock(self, ip: str) -> int:
        """Return remaining lock seconds (>0) if IP is currently locked out, else 0."""
        now = time.time()
        with self.auth_lock:
            rec = self.failed_ips.get(ip)
            if rec and rec["lock_until"] > now:
                return max(1, math.ceil(rec["lock_until"] - now))
            return 0

    def record_auth_failure(self, ip: str) -> None:
        """Record a failed login attempt for ip; lock 60s after 5 failures, doubling up to 15 min."""
        if self.failure_delay_s > 0:
            time.sleep(self.failure_delay_s)
        now = time.time()
        with self.auth_lock:
            rec = self.failed_ips.setdefault(ip, {"failures": 0.0, "lock_until": 0.0, "lock_dur": 0.0})
            rec["failures"] += 1.0
            if rec["failures"] >= MAX_FAILURES:
                prev_dur = rec["lock_dur"]
                new_dur = float(INITIAL_LOCK_S) if prev_dur <= 0 else min(float(MAX_LOCK_S), prev_dur * 2.0)
                rec["lock_dur"] = new_dur
                rec["lock_until"] = now + new_dur

    def clear_auth_failures(self, ip: str) -> None:
        """Reset failure tracking for ip upon successful login."""
        with self.auth_lock:
            self.failed_ips.pop(ip, None)


class PortalHandler(BaseHTTPRequestHandler):
    server_version = "DoOrDiePortal/3.1"

    def log_message(self, format, *args):
        return  # Keep terminal output tidy

    def send_security_headers(self, csp_nonce: str | None = None) -> None:
        """Attach defensive HTTP security headers on every response."""
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        if csp_nonce:
            csp = (
                f"default-src 'self'; script-src 'nonce-{csp_nonce}'; "
                "style-src 'unsafe-inline'; media-src 'self'; img-src 'self' data:; frame-ancestors 'none'"
            )
        else:
            csp = "default-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"
        self.send_header("Content-Security-Policy", csp)

    def _cookie_token(self) -> str:
        raw_cookie = self.headers.get("Cookie", "")
        c = cookies.SimpleCookie()
        try:
            c.load(raw_cookie)
        except Exception:
            return ""
        morsel = c.get("doordie_auth")
        return morsel.value if morsel else ""

    def is_authed(self) -> bool:
        tok = self._cookie_token()
        if not tok:
            return False
        return self.server.validate_session(tok)

    def send_bytes(
        self,
        code: int,
        ctype: str,
        data: bytes,
        extra_headers: dict[str, str] | None = None,
        csp_nonce: str | None = None,
        send_body: bool = True,
    ) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_security_headers(csp_nonce=csp_nonce)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        if send_body:
            self.wfile.write(data)

    def send_json(self, code: int, obj: dict, extra_headers: dict[str, str] | None = None) -> None:
        self.send_bytes(
            code,
            "application/json; charset=utf-8",
            json.dumps(obj).encode("utf-8"),
            extra_headers=extra_headers,
        )

    def do_HEAD(self) -> None:
        try:
            self._handle_read(send_body=False)
        except Exception:
            try:
                self.send_json(500, {"ok": False, "error": "Internal server error"})
            except Exception:
                pass

    def do_GET(self) -> None:
        try:
            self._handle_read(send_body=True)
        except Exception:
            try:
                self.send_json(500, {"ok": False, "error": "Internal server error"})
            except Exception:
                pass

    def _handle_read(self, send_body: bool) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            self.send_bytes(
                200,
                "application/json; charset=utf-8",
                json.dumps({"ok": True, "service": "doordie_phone_portal"}).encode("utf-8"),
                send_body=send_body,
            )
            return

        if path == "/logout":
            self.server.revoke_session(self._cookie_token())
            self.send_response(302)
            self.send_header("Set-Cookie", "doordie_auth=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
            self.send_header("Location", "/")
            self.send_security_headers()
            self.end_headers()
            return

        if not self.is_authed():
            if path.startswith("/api/"):
                self.send_bytes(
                    401,
                    "application/json; charset=utf-8",
                    json.dumps({"ok": False, "error": "Unauthorized"}).encode("utf-8"),
                    send_body=send_body,
                )
            elif path.startswith(("/media/", "/download/", "/thumb/")):
                self.send_bytes(401, "text/plain; charset=utf-8", b"Unauthorized", send_body=send_body)
            else:
                self.send_bytes(
                    200,
                    "text/html; charset=utf-8",
                    render_login_html(pin_digits=self.server.pin_digits),
                    send_body=send_body,
                )
            return

        if path == "/":
            nonce = secrets.token_urlsafe(16)
            host_hdr = self.headers.get("Host")
            lan_url = f"http://{host_hdr}" if host_hdr else f"http://{get_lan_ip()}:{self.server.server_address[1]}"
            self.send_bytes(
                200,
                "text/html; charset=utf-8",
                render_app_html(lan_url, nonce),
                csp_nonce=nonce,
                send_body=send_body,
            )
            return

        if path == "/api/status":
            payload = {
                "ok": True,
                "updated_at": datetime.datetime.now().strftime("%H:%M:%S"),
                "exports": list_dir_meta(self.server.exports_dir, (".mp4", ".mov", ".webm")),
                "inputs": list_dir_meta(self.server.inputs_dir, (".txt", ".md")),
                "log": read_log_text(self.server.log_file),
            }
            self.send_bytes(
                200,
                "application/json; charset=utf-8",
                json.dumps(payload).encode("utf-8"),
                send_body=send_body,
            )
            return

        if path == "/api/jobs":
            self.send_bytes(
                200,
                "application/json; charset=utf-8",
                json.dumps({"ok": True, "jobs": self.server.jobs.list_jobs()}).encode("utf-8"),
                send_body=send_body,
            )
            return

        if path.startswith("/api/jobs/"):
            job_id = path[len("/api/jobs/"):]
            job = self.server.jobs.get_job(job_id)
            if job is None:
                self.send_bytes(
                    404,
                    "application/json; charset=utf-8",
                    json.dumps({"ok": False, "error": "Job not found"}).encode("utf-8"),
                    send_body=send_body,
                )
                return
            self.send_bytes(
                200,
                "application/json; charset=utf-8",
                json.dumps({"ok": True, "job": job}).encode("utf-8"),
                send_body=send_body,
            )
            return

        if path.startswith("/api/metadata/"):
            rest = path[len("/api/metadata/"):]
            parts = rest.split("/")
            if len(parts) != 2:
                self.send_bytes(
                    400,
                    "application/json; charset=utf-8",
                    json.dumps({"ok": False, "error": "Expected /api/metadata/<slug>/<lang>"}).encode("utf-8"),
                    send_body=send_body,
                )
                return
            slug, lang = unquote(parts[0]), unquote(parts[1])
            meta = load_export_metadata(self.server.workspace_dir, slug, lang)
            if meta is None:
                self.send_bytes(
                    400,
                    "application/json; charset=utf-8",
                    json.dumps({"ok": False, "error": "Invalid slug or language"}).encode("utf-8"),
                    send_body=send_body,
                )
                return
            self.send_bytes(
                200,
                "application/json; charset=utf-8",
                json.dumps(meta).encode("utf-8"),
                send_body=send_body,
            )
            return

        if path.startswith(("/media/", "/download/", "/thumb/")):
            is_dl = path.startswith("/download/")
            if path.startswith("/download/"):
                fname = path[len("/download/"):]
            elif path.startswith("/media/"):
                fname = path[len("/media/"):]
            else:
                fname = path[len("/thumb/"):]
            fpath = safe_child(self.server.exports_dir, fname)
            if not fpath:
                self.send_bytes(404, "text/plain; charset=utf-8", b"File not found", send_body=send_body)
                return
            self.serve_video(fpath, as_attachment=is_dl, send_body=send_body)
            return

        self.send_bytes(404, "text/plain; charset=utf-8", b"Not found", send_body=send_body)

    def serve_video(self, fpath: Path, as_attachment: bool, send_body: bool = True) -> None:
        size = fpath.stat().st_size
        ctype = mimetypes.guess_type(fpath.name)[0] or ("image/png" if fpath.suffix.lower() == ".png" else "video/mp4")
        status, start, end = parse_range_header(self.headers.get("Range"), size)
        if status == 416:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Accept-Ranges", "bytes")
            self.send_security_headers()
            self.end_headers()
            return

        length = 0 if size == 0 else (end - start + 1)
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        self.send_security_headers()
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if as_attachment:
            ascii_name = fpath.name.encode("ascii", errors="ignore").decode("ascii").replace('"', "") or "asset.bin"
            utf8_name = quote(fpath.name, safe="")
            self.send_header("Content-Disposition", f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}')
        self.end_headers()

        if not send_body or length == 0:
            return

        with fpath.open("rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                chunk = f.read(min(65536, remaining))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    break
                remaining -= len(chunk)

    def _same_origin_ok(self) -> bool:
        host = (self.headers.get("Host") or "").strip().lower()
        if not host:
            return False
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True
        parsed_origin = urlparse(origin)
        return parsed_origin.netloc.lower() == host

    def do_POST(self) -> None:
        try:
            self._handle_post()
        except Exception:
            try:
                self.send_json(400, {"ok": False, "error": "Malformed POST request"})
            except Exception:
                pass

    def _handle_post(self) -> None:
        parsed = urlparse(self.path)
        raw_clen = self.headers.get("Content-Length")
        clen = 0
        if raw_clen is not None:
            try:
                clen = int(raw_clen.strip())
            except ValueError:
                self.send_json(400, {"ok": False, "error": "Invalid Content-Length header"})
                return
            if clen < 0:
                self.send_json(400, {"ok": False, "error": "Negative Content-Length header"})
                return
            if clen > MAX_POST_BYTES:
                self.send_json(413, {"ok": False, "error": "Payload too large (max 256 KB)"})
                return

        raw = self.rfile.read(clen) if clen > 0 else b""
        client_ip = self.client_address[0] if self.client_address else "unknown"

        if parsed.path == "/login":
            retry_after = self.server.check_ip_lock(client_ip)
            if retry_after > 0:
                self.send_json(
                    429,
                    {"ok": False, "error": "Too many failed PIN attempts"},
                    extra_headers={"Retry-After": str(retry_after)},
                )
                return

            form = parse_qs(raw.decode("utf-8", errors="replace"))
            pin = (form.get("pin") or [""])[0].strip()
            expected_b = self.server.portal_pin.encode("utf-8")
            got_b = pin.encode("utf-8", errors="ignore")
            if hmac.compare_digest(got_b, expected_b):
                self.server.clear_auth_failures(client_ip)
                token = self.server.create_session()
                self.send_response(302)
                self.send_header(
                    "Set-Cookie",
                    f"doordie_auth={token}; Path=/; Max-Age={SESSION_TTL_S}; HttpOnly; SameSite=Strict",
                )
                self.send_header("Location", "/")
                self.send_security_headers()
                self.end_headers()
            else:
                self.server.record_auth_failure(client_ip)
                self.send_bytes(
                    401,
                    "text/html; charset=utf-8",
                    render_login_html(pin_digits=self.server.pin_digits, err=f"Incorrect {self.server.pin_digits}-digit PIN"),
                )
            return

        if not self.is_authed():
            self.send_json(401, {"ok": False, "error": "Unauthorized"})
            return

        if not self._same_origin_ok():
            self.send_json(403, {"ok": False, "error": "Invalid Origin or missing Host"})
            return

        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            self.send_json(415, {"ok": False, "error": "Content-Type must be application/json"})
            return

        if parsed.path == "/api/jobs":
            try:
                data = json.loads(raw.decode("utf-8"))
                rec = self.server.jobs.submit_job(data)
                self.send_json(202, {"ok": True, "job": rec})
            except Exception as exc:
                self.send_json(400, {"ok": False, "error": str(exc)})
            return

        if parsed.path == "/api/drop":
            try:
                data = json.loads(raw.decode("utf-8"))
                if not isinstance(data, dict):
                    self.send_json(400, {"ok": False, "error": "JSON object expected"})
                    return
                text = str(data.get("text") or "").strip()
                if not text:
                    self.send_json(400, {"ok": False, "error": "Empty script/topic"})
                    return
                raw_slug = str(data.get("slug") or "").strip().lower()
                slug = re.sub(r"[^a-z0-9_-]+", "_", raw_slug).strip("_")
                if not slug:
                    slug = "mobile_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                out_file = unique_input_path(self.server.inputs_dir, slug)
                out_file.write_text(text + "\n", encoding="utf-8")
                self.send_json(200, {"ok": True, "file": out_file.name})
            except Exception as exc:
                self.send_json(400, {"ok": False, "error": str(exc)})
            return

        self.send_json(404, {"ok": False, "error": "Not found"})


def main() -> None:
    ap = argparse.ArgumentParser(description="DoOrDie Dark Green-Space Studio & Mobile Companion Portal")
    ap.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default 0.0.0.0)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default 8787)")
    ap.add_argument("--root", type=Path, default=STUDIO_ROOT, help="Studio root directory")
    ap.add_argument("--pin-digits", type=int, default=4, help="Number of digits for PIN (default 4)")
    args = ap.parse_args()

    srv = PortalServer((args.host, args.port), PortalHandler, studio_root=args.root, pin_digits=args.pin_digits)
    srv.inputs_dir.mkdir(parents=True, exist_ok=True)
    srv.exports_dir.mkdir(parents=True, exist_ok=True)
    lan_ip = get_lan_ip()
    print(f"DoOrDie Studio Portal listening on http://{args.host}:{args.port}")
    print(f"Wi-Fi URL : http://{lan_ip}:{args.port}")
    print(f"PIN File  : {srv.pin_file} ({args.pin_digits}-digit PIN: {srv.portal_pin})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nPortal stopped.")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
