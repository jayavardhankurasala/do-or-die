#!/usr/bin/env python3
"""Lightweight PIN-protected mobile companion server for E:\\doordie (<20 MB RAM, stdlib only)."""

import datetime
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import socket
import sys
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

STUDIO_ROOT = Path(r"E:\doordie")
INPUTS_DIR = STUDIO_ROOT / "Inputs"
EXPORTS_DIR = STUDIO_ROOT / "Exports"
LOG_FILE = STUDIO_ROOT / "Workspace" / "automation_log.md"
PIN_FILE = STUDIO_ROOT / "Workspace" / ".portal_pin"
HOST = "0.0.0.0"
PORT = 8787

SESSION_SECRET = secrets.token_hex(32).encode("utf-8")


def load_or_create_pin() -> str:
    PIN_FILE.parent.mkdir(parents=True, exist_ok=True)
    if PIN_FILE.exists():
        pin = PIN_FILE.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"\d{4}", pin):
            return pin
    pin = f"{secrets.randbelow(9000) + 1000}"
    PIN_FILE.write_text(pin + "\n", encoding="utf-8")
    return pin


PORTAL_PIN = load_or_create_pin()
TOKEN = hmac.new(SESSION_SECRET, PORTAL_PIN.encode("utf-8"), hashlib.sha256).hexdigest()


def get_lan_ip() -> str:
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
    clean = Path(unquote(name)).name
    if not clean or clean in (".", ".."):
        return None
    target = (base / clean).resolve()
    if target.parent != base.resolve() or not target.is_file():
        return None
    return target


def list_dir_meta(directory: Path, exts: tuple[str, ...]) -> list[dict]:
    if not directory.exists():
        return []
    items = []
    for p in sorted(directory.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file() and p.suffix.lower() in exts:
            st = p.stat()
            items.append({
                "name": p.name,
                "size_mb": round(st.st_size / (1024 * 1024), 2),
                "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
    return items


def read_log_text() -> str:
    if LOG_FILE.exists():
        return LOG_FILE.read_text(encoding="utf-8", errors="replace")[-8000:]
    return "No runs logged yet (E:\\doordie\\Workspace\\automation_log.md will appear after the first /automation run)."


def render_login_html(err: str = "") -> bytes:
    err_html = f'<div class="err">{html.escape(err)}</div>' if err else ""
    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<title>DoOrDie Studio · Unlock</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#0e1217;color:#f8fafc;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px}}
  .card{{width:100%;max-width:380px;background:#171d26;border:2px solid #2b3544;border-radius:20px;padding:28px 22px;text-align:center;box-shadow:0 16px 40px rgba(0,0,0,.45)}}
  h1{{font-size:22px;margin-bottom:6px;color:#fbbf24}}
  p{{font-size:14px;color:#94a3b8;margin-bottom:20px}}
  input{{width:100%;font-size:28px;letter-spacing:12px;text-align:center;padding:14px;border-radius:12px;border:2px solid #334155;background:#0e1217;color:#fff;margin-bottom:14px}}
  button{{width:100%;padding:14px;font-size:16px;font-weight:700;border:none;border-radius:12px;background:#fbbf24;color:#0b0a0c;cursor:pointer}}
  .err{{background:#7f1d1d;color:#fecaca;padding:10px;border-radius:10px;margin-bottom:14px;font-size:13px}}
</style>
</head>
<body>
  <form class="card" method="POST" action="/login">
    <h1>DoOrDie Studio</h1>
    <p>Enter 4-digit PIN to open mobile console</p>
    {err_html}
    <input type="password" name="pin" inputmode="numeric" pattern="[0-9]{{4}}" maxlength="4" placeholder="••••" required autofocus>
    <button type="submit">Unlock Studio</button>
  </form>
</body>
</html>"""
    return body.encode("utf-8")


def render_app_html(lan_url: str) -> bytes:
    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>DoOrDie Mobile Studio</title>
<style>
  *{{box-sizing:border-box;margin:0;padding:0}}
  body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;background:#0d1117;color:#f1f5f9;padding:14px;max-width:720px;margin:0 auto}}
  header{{display:flex;justify-content:space-between;align-items:center;padding:10px 4px 16px}}
  h1{{font-size:20px;color:#fbbf24}}
  .pill{{font-size:12px;color:#94a3b8;background:#1e293b;padding:5px 10px;border-radius:999px;text-decoration:none}}
  .card{{background:#161c25;border:1px solid #283342;border-radius:16px;padding:16px;margin-bottom:14px}}
  h2{{font-size:15px;text-transform:uppercase;letter-spacing:.06em;color:#38bdf8;margin-bottom:10px}}
  input,textarea{{width:100%;background:#0d1117;color:#f8fafc;border:1px solid #334155;border-radius:10px;padding:10px 12px;font-size:15px;margin-bottom:10px;font-family:inherit}}
  textarea{{min-height:96px;resize:vertical}}
  .btn{{display:inline-block;padding:10px 14px;border-radius:10px;font-weight:700;font-size:14px;text-decoration:none;border:none;cursor:pointer}}
  .btn-gold{{background:#fbbf24;color:#0b0a0c;width:100%;font-size:15px;padding:12px}}
  .btn-play{{background:#2563eb;color:#fff}}
  .btn-dl{{background:#10b981;color:#052e16}}
  .row{{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:10px 0;border-bottom:1px solid #222c3a}}
  .row:last-child{{border-bottom:none}}
  .meta{{font-size:12px;color:#94a3b8;margin-top:2px}}
  .actions{{display:flex;gap:6px;flex-shrink:0}}
  video{{width:100%;max-height:70vh;border-radius:12px;background:#000;margin-top:10px;display:none}}
  pre{{background:#0d1117;border:1px solid #283342;border-radius:10px;padding:10px;font-size:12px;line-height:1.45;white-space:pre-wrap;word-break:break-word;max-height:260px;overflow:auto;color:#cbd5e1}}
  .msg{{font-size:13px;color:#34d399;margin-top:8px;min-height:18px}}
</style>
</head>
<body>
  <header>
    <div>
      <h1>DoOrDie Studio</h1>
      <div class="meta">{html.escape(lan_url)}</div>
    </div>
    <a class="pill" href="/logout">Lock</a>
  </header>

  <section class="card">
    <h2>Quick Script / Topic Drop</h2>
    <form id="dropForm">
      <input type="text" id="slugInput" placeholder="Optional filename slug (e.g. volcano_bunker)">
      <textarea id="scriptInput" placeholder="Paste topic idea or script for /studio-pipeline..." required></textarea>
      <button class="btn btn-gold" type="submit">Save to E:\\doordie\\Inputs\\</button>
      <div class="msg" id="dropMsg"></div>
    </form>
  </section>

  <section class="card">
    <h2>Exports (Preview &amp; 1-Tap Save)</h2>
    <div id="exportsList">Loading...</div>
    <video id="player" controls playsinline preload="metadata"></video>
  </section>

  <section class="card">
    <h2>Queued Inputs</h2>
    <div id="inputsList">Loading...</div>
  </section>

  <section class="card">
    <h2>Live Automation Log <span class="meta" id="refreshTime"></span></h2>
    <pre id="logBox">Loading...</pre>
  </section>

<script>
const esc = s => String(s).replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
function previewVid(name) {{
  const v = document.getElementById("player");
  v.style.display = "block";
  v.src = "/media/" + encodeURIComponent(name);
  v.play().catch(()=>{{}});
}}
async function refreshStatus() {{
  try {{
    const r = await fetch("/api/status");
    if (r.status === 401) {{ location.reload(); return; }}
    const d = await r.json();
    document.getElementById("refreshTime").textContent = "· " + d.updated_at;
    document.getElementById("logBox").textContent = d.log;
    document.getElementById("exportsList").innerHTML = d.exports.length ? d.exports.map(f =>
      `<div class="row">
        <div><div><b>${{esc(f.name)}}</b></div><div class="meta">${{f.size_mb}} MB · ${{esc(f.mtime)}}</div></div>
        <div class="actions">
          <button class="btn btn-play" type="button" data-name="${{esc(f.name)}}" onclick="previewVid(this.dataset.name)">Play</button>
          <a class="btn btn-dl" href="/download/${{encodeURIComponent(f.name)}}">Save</a>
        </div>
      </div>`
    ).join("") : '<div class="meta">No .mp4 files in Exports/ yet.</div>';
    document.getElementById("inputsList").innerHTML = d.inputs.length ? d.inputs.map(f =>
      `<div class="row"><div><b>${{esc(f.name)}}</b></div><div class="meta">${{esc(f.mtime)}}</div></div>`
    ).join("") : '<div class="meta">Inputs/ queue is empty.</div>';
  }} catch (e) {{}}
}}
document.getElementById("dropForm").addEventListener("submit", async (e) => {{
  e.preventDefault();
  const slug = document.getElementById("slugInput").value.trim();
  const text = document.getElementById("scriptInput").value.trim();
  if (!text) return;
  const r = await fetch("/api/drop", {{
    method: "POST",
    headers: {{"Content-Type": "application/json"}},
    body: JSON.stringify({{slug, text}})
  }});
  const res = await r.json();
  document.getElementById("dropMsg").textContent = res.ok ? ("Saved: " + res.file) : ("Error: " + res.error);
  if (res.ok) {{
    document.getElementById("scriptInput").value = "";
    document.getElementById("slugInput").value = "";
    refreshStatus();
  }}
}});
refreshStatus();
setInterval(refreshStatus, 5000);
</script>
</body>
</html>"""
    return body.encode("utf-8")


class PortalHandler(BaseHTTPRequestHandler):
    server_version = "DoOrDiePortal/1.0"

    def log_message(self, format, *args):
        return  # Keep terminal output tidy

    def is_authed(self) -> bool:
        raw_cookie = self.headers.get("Cookie", "")
        c = cookies.SimpleCookie()
        try:
            c.load(raw_cookie)
        except Exception:
            return False
        morsel = c.get("doordie_auth")
        return bool(morsel and hmac.compare_digest(morsel.value, TOKEN))

    def send_bytes(self, code: int, ctype: str, data: bytes, extra_headers: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, code: int, obj: dict):
        self.send_bytes(code, "application/json; charset=utf-8", json.dumps(obj).encode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            self.send_json(200, {"ok": True, "service": "doordie_phone_portal"})
            return

        if path == "/logout":
            self.send_response(302)
            self.send_header("Set-Cookie", "doordie_auth=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")
            self.send_header("Location", "/")
            self.end_headers()
            return

        if not self.is_authed():
            if path.startswith("/api/"):
                self.send_json(401, {"ok": False, "error": "Unauthorized"})
            else:
                self.send_bytes(200, "text/html; charset=utf-8", render_login_html())
            return

        if path == "/":
            lan_url = f"http://{get_lan_ip()}:{PORT}"
            self.send_bytes(200, "text/html; charset=utf-8", render_app_html(lan_url))
            return

        if path == "/api/status":
            payload = {
                "ok": True,
                "updated_at": datetime.datetime.now().strftime("%H:%M:%S"),
                "exports": list_dir_meta(EXPORTS_DIR, (".mp4", ".mov", ".webm")),
                "inputs": list_dir_meta(INPUTS_DIR, (".txt", ".md")),
                "log": read_log_text(),
            }
            self.send_json(200, payload)
            return

        if path.startswith("/media/") or path.startswith("/download/"):
            is_dl = path.startswith("/download/")
            fname = path[len("/download/"):] if is_dl else path[len("/media/"):]
            fpath = safe_child(EXPORTS_DIR, fname)
            if not fpath:
                self.send_bytes(404, "text/plain; charset=utf-8", b"File not found")
                return
            self.serve_video(fpath, as_attachment=is_dl)
            return

        self.send_bytes(404, "text/plain; charset=utf-8", b"Not found")

    def serve_video(self, fpath: Path, as_attachment: bool):
        size = fpath.stat().st_size
        ctype = mimetypes.guess_type(fpath.name)[0] or "video/mp4"
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        status = 200
        if rng and rng.startswith("bytes="):
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = min(size - 1, int(m.group(2)))
                if start <= end < size:
                    status = 206
                else:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if as_attachment:
            self.send_header("Content-Disposition", f'attachment; filename="{fpath.name}"')
        self.end_headers()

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

    def do_POST(self):
        parsed = urlparse(self.path)
        clen = min(262144, int(self.headers.get("Content-Length", "0") or "0"))
        raw = self.rfile.read(clen) if clen > 0 else b""

        if parsed.path == "/login":
            form = parse_qs(raw.decode("utf-8", errors="replace"))
            pin = (form.get("pin") or [""])[0].strip()
            if hmac.compare_digest(pin, PORTAL_PIN):
                self.send_response(302)
                self.send_header("Set-Cookie", f"doordie_auth={TOKEN}; Path=/; Max-Age=604800; HttpOnly; SameSite=Lax")
                self.send_header("Location", "/")
                self.end_headers()
            else:
                self.send_bytes(401, "text/html; charset=utf-8", render_login_html("Incorrect 4-digit PIN"))
            return

        if not self.is_authed():
            self.send_json(401, {"ok": False, "error": "Unauthorized"})
            return

        if parsed.path == "/api/drop":
            try:
                data = json.loads(raw.decode("utf-8"))
                text = (data.get("text") or "").strip()
                if not text:
                    self.send_json(400, {"ok": False, "error": "Empty script/topic"})
                    return
                raw_slug = (data.get("slug") or "").strip().lower()
                slug = re.sub(r"[^a-z0-9_-]+", "_", raw_slug).strip("_")
                if not slug:
                    slug = "mobile_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                INPUTS_DIR.mkdir(parents=True, exist_ok=True)
                out_file = INPUTS_DIR / f"{slug}.md"
                out_file.write_text(text + "\n", encoding="utf-8")
                self.send_json(200, {"ok": True, "file": out_file.name})
            except Exception as exc:
                self.send_json(400, {"ok": False, "error": str(exc)})
            return

        self.send_json(404, {"ok": False, "error": "Not found"})


def main():
    INPUTS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    lan_ip = get_lan_ip()
    print(f"DoOrDie Mobile Portal listening on http://{HOST}:{PORT}")
    print(f"Wi-Fi URL : http://{lan_ip}:{PORT}")
    print(f"PIN File  : {PIN_FILE} (4-digit PIN: {PORTAL_PIN})")
    srv = ThreadingHTTPServer((HOST, PORT), PortalHandler)
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nPortal stopped.")
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
