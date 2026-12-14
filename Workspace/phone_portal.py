#!/usr/bin/env python3
"""Lightweight PIN-protected mobile companion server for DoOrDie Studio (<20 MB RAM, stdlib only)."""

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


def list_dir_meta(directory: Path, exts: tuple[str, ...]) -> list[dict]:
    """List matching files inside directory sorted newest-first."""
    if not directory.exists():
        return []
    items = []
    for p in sorted(directory.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in exts:
            st = p.stat()
            items.append({
                "name": p.name,
                "size_mb": round(st.st_size / (1024 * 1024), 2),
                "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
    return items


def read_log_text(log_file: Path) -> str:
    """Read tail of automation_log.md safely."""
    if log_file.exists():
        return log_file.read_text(encoding="utf-8", errors="replace")[-8000:]
    return "No runs logged yet (Workspace/automation_log.md will appear after the first /automation run)."


def render_login_html(pin_digits: int = 4, err: str = "") -> bytes:
    """Render mobile PIN unlock page."""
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
    <p>Enter {pin_digits}-digit PIN to open mobile console</p>
    {err_html}
    <input type="password" name="pin" inputmode="numeric" pattern="[0-9]{{{pin_digits}}}" maxlength="{pin_digits}" placeholder="••••" required autofocus>
    <button type="submit">Unlock Studio</button>
  </form>
</body>
</html>"""
    return body.encode("utf-8")


def render_app_html(lan_url: str, script_nonce: str) -> bytes:
    """Render authenticated mobile studio console using strict CSP script nonce."""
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
      <button class="btn btn-gold" type="submit">Save to Inputs/</button>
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

<script nonce="{html.escape(script_nonce)}">
const esc = s => String(s).replace(/[&<>"']/g, m => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[m]));
function previewVid(name) {{
  const v = document.getElementById("player");
  v.style.display = "block";
  v.src = "/media/" + encodeURIComponent(name);
  v.play().catch(()=>{{}});
}}
document.getElementById("exportsList").addEventListener("click", (e) => {{
  const btn = e.target.closest("[data-play-name]");
  if (btn) previewVid(btn.dataset.playName);
}});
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
          <button class="btn btn-play" type="button" data-play-name="${{esc(f.name)}}">Play</button>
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


class PortalServer(ThreadingHTTPServer):
    """HTTP server holding isolated per-instance paths, sessions, and rate-limiter state."""

    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        RequestHandlerClass,
        studio_root: Path,
        pin_digits: int = 4,
        failure_delay_s: float = FAILURE_DELAY_S,
    ):
        self.studio_root = studio_root
        self.inputs_dir = studio_root / "Inputs"
        self.exports_dir = studio_root / "Exports"
        self.log_file = studio_root / "Workspace" / "automation_log.md"
        self.pin_file = studio_root / "Workspace" / ".portal_pin"
        self.pin_digits = pin_digits
        self.portal_pin = load_or_create_pin(self.pin_file, pin_digits=pin_digits)
        self.failure_delay_s = failure_delay_s
        self.auth_lock = threading.Lock()
        self.sessions: dict[bytes, float] = {}
        self.failed_ips: dict[str, dict[str, float]] = {}
        super().__init__(server_address, RequestHandlerClass)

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
    server_version = "DoOrDiePortal/2.0"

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
                "style-src 'unsafe-inline'; media-src 'self'; img-src 'self'; frame-ancestors 'none'"
            )
        else:
            csp = "default-src 'self'; frame-ancestors 'none'"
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

        if path.startswith(("/media/", "/download/")):
            is_dl = path.startswith("/download/")
            fname = path[len("/download/"):] if is_dl else path[len("/media/"):]
            fpath = safe_child(self.server.exports_dir, fname)
            if not fpath:
                self.send_bytes(404, "text/plain; charset=utf-8", b"File not found", send_body=send_body)
                return
            self.serve_video(fpath, as_attachment=is_dl, send_body=send_body)
            return

        self.send_bytes(404, "text/plain; charset=utf-8", b"Not found", send_body=send_body)

    def serve_video(self, fpath: Path, as_attachment: bool, send_body: bool = True) -> None:
        size = fpath.stat().st_size
        ctype = mimetypes.guess_type(fpath.name)[0] or "video/mp4"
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
            ascii_name = fpath.name.encode("ascii", errors="ignore").decode("ascii").replace('"', "") or "video.mp4"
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

        if parsed.path == "/api/drop":
            if not self._same_origin_ok():
                self.send_json(403, {"ok": False, "error": "Invalid Origin or missing Host"})
                return
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":
                self.send_json(415, {"ok": False, "error": "Content-Type must be application/json"})
                return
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
    ap = argparse.ArgumentParser(description="DoOrDie Mobile Companion Portal")
    ap.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default 0.0.0.0)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default 8787)")
    ap.add_argument("--root", type=Path, default=STUDIO_ROOT, help="Studio root directory")
    ap.add_argument("--pin-digits", type=int, default=4, help="Number of digits for PIN (default 4)")
    args = ap.parse_args()

    srv = PortalServer((args.host, args.port), PortalHandler, studio_root=args.root, pin_digits=args.pin_digits)
    srv.inputs_dir.mkdir(parents=True, exist_ok=True)
    srv.exports_dir.mkdir(parents=True, exist_ok=True)
    lan_ip = get_lan_ip()
    print(f"DoOrDie Mobile Portal listening on http://{args.host}:{args.port}")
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
