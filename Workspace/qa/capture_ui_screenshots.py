#!/usr/bin/env python3
"""Render authenticated Desktop (1440x900) and Mobile (390x844) screenshots of Dark Green-Space Studio UI."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

import phone_portal  # noqa: E402
from lib.paths import DOORDIE_ROOT, TMP_DIR, configure_temp_env, find_headless_chrome  # noqa: E402


class _QAPortalHandler(phone_portal.PortalHandler):
    """Localhost-only QA harness handler that opens an authenticated session + auto-expands the first drawer."""

    def do_GET(self) -> None:
        if self.path == "/qa-enter":
            tok = self.server.create_session()
            self.send_response(302)
            self.send_header("Set-Cookie", f"doordie_auth={tok}; Path=/; HttpOnly; SameSite=Strict")
            self.send_header("Location", "/")
            self.send_security_headers()
            self.end_headers()
            return
        super().do_GET()

    def send_bytes(self, code, ctype, data, extra_headers=None, csp_nonce=None, send_body=True):
        # Inject one-line QA auto-expand clicker cleanly inside the CSP nonce block on the QA harness only
        if ctype.startswith("text/html") and csp_nonce and b"setInterval(refreshStatus" in data:
            hook = (
                f'<script nonce="{csp_nonce}">'
                "setTimeout(async () => {"
                '  const btn = document.querySelector(\'[data-toggle-drawer="mariana_bedroom_en.mp4"]\')'
                '    || document.querySelector("[data-toggle-drawer]");'
                "  if (btn) {"
                "    btn.click();"
                "  }"
                "}, 600);"
                "</script></body>"
            ).encode("utf-8")
            data = data.replace(b"</body>", hook)
        super().send_bytes(code, ctype, data, extra_headers=extra_headers, csp_nonce=csp_nonce, send_body=send_body)


def capture() -> tuple[Path, Path]:
    configure_temp_env()
    chrome = find_headless_chrome()
    qa_dir = WORKSPACE_DIR / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    desktop_png = qa_dir / "ui_desktop.png"
    mobile_png = qa_dir / "ui_mobile.png"

    def noop_runner(job, progress):
        return []

    srv = phone_portal.PortalServer(
        ("127.0.0.1", 0),
        _QAPortalHandler,
        studio_root=DOORDIE_ROOT,
        failure_delay_s=0.0,
        job_runner=noop_runner,
    )
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    work_dir = TMP_DIR / f"qa_ui_{uuid.uuid4().hex[:8]}"
    work_dir.mkdir(parents=True, exist_ok=True)
    env = configure_temp_env(os.environ.copy())

    try:
        port = srv.server_address[1]
        url = f"http://127.0.0.1:{port}/qa-enter"

        for label, size, out_png in (
            ("desktop", "1440,1240", desktop_png),
            ("mobile", "390,844", mobile_png),
        ):
            prof = work_dir / f"prof_{label}"
            prof.mkdir(parents=True, exist_ok=True)
            cmd = [
                str(chrome),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--virtual-time-budget=2500",
                f"--user-data-dir={prof}",
                f"--window-size={size}",
                f"--screenshot={out_png}",
                url,
            ]
            subprocess.run(cmd, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45)
            time.sleep(0.2)
    finally:
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(work_dir, ignore_errors=True)

    return desktop_png, mobile_png


if __name__ == "__main__":
    d_png, m_png = capture()
    print(f"Captured {d_png} and {m_png}")
