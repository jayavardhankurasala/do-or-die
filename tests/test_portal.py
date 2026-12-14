"""Regression & hardening tests for Workspace/phone_portal.py."""

import http.client
import json
import threading
import time
from pathlib import Path
from urllib.parse import urlencode

import phone_portal
import pytest


@pytest.fixture()
def portal_srv(tmp_path: Path):
    (tmp_path / "Inputs").mkdir()
    (tmp_path / "Exports").mkdir()
    (tmp_path / "Workspace").mkdir()
    pin_file = tmp_path / "Workspace" / ".portal_pin"
    pin_file.write_text("4242\n", encoding="utf-8")
    (tmp_path / "Exports" / "sample.mp4").write_bytes(bytes(range(100)))

    srv = phone_portal.PortalServer(
        ("127.0.0.1", 0),
        phone_portal.PortalHandler,
        studio_root=tmp_path,
        pin_digits=4,
        failure_delay_s=0.0,
    )
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv, tmp_path
    srv.shutdown()
    srv.server_close()
    t.join(timeout=2)


def _req(srv, method: str, path: str, body: bytes | None = None, headers: dict | None = None):
    port = srv.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.request(method, path, body=body, headers=headers or {})
    resp = conn.getresponse()
    data = resp.read()
    hdrs = {k.lower(): v for k, v in resp.getheaders()}
    conn.close()
    return resp.status, hdrs, data


def _login(srv, pin: str = "4242") -> str:
    body = urlencode({"pin": pin}).encode("utf-8")
    status, hdrs, _ = _req(
        srv,
        "POST",
        "/login",
        body=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert status == 302
    cookie = hdrs["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=Strict" in cookie
    return cookie.split(";", 1)[0]


def test_rate_limit_lockout_on_6th_wrong_pin(portal_srv):
    srv, _ = portal_srv
    for i in range(5):
        status, _, _ = _req(
            srv,
            "POST",
            "/login",
            body=urlencode({"pin": "0000"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert status == 401, f"Attempt {i + 1} expected 401"

    status, hdrs, _ = _req(
        srv,
        "POST",
        "/login",
        body=urlencode({"pin": "0000"}).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert status == 429
    assert int(hdrs["retry-after"]) >= 1


def test_non_ascii_pin_and_cookie_stay_up(portal_srv):
    import socket

    srv, _ = portal_srv
    body = urlencode({"pin": "नमस्ते"}).encode("utf-8")
    status, _, _ = _req(
        srv,
        "POST",
        "/login",
        body=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert status == 401

    port = srv.server_address[1]
    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        s.sendall(
            "GET /api/status HTTP/1.1\r\nHost: 127.0.0.1\r\nCookie: doordie_auth=नहीं\r\n\r\n".encode()
        )
        raw = s.recv(4096).decode("utf-8", errors="replace")
    assert "401" in raw.splitlines()[0]

    status3, _, _ = _req(srv, "GET", "/health")
    assert status3 == 200


def test_bad_content_length_and_oversize_body(portal_srv):
    srv, _ = portal_srv
    port = srv.server_address[1]
    import socket

    with socket.create_connection(("127.0.0.1", port), timeout=5) as s:
        s.sendall(b"POST /login HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: abc\r\n\r\n")
        raw = s.recv(4096).decode("utf-8", errors="replace")
    assert "400" in raw.splitlines()[0]

    cookie = _login(srv)
    status, _, _ = _req(
        srv,
        "POST",
        "/api/drop",
        body=b"{}",
        headers={
            "Cookie": cookie,
            "Content-Type": "application/json",
            "Content-Length": str(300 * 1024),
        },
    )
    assert status == 413


def test_rfc7233_suffix_range_and_head_and_416(portal_srv):
    srv, _ = portal_srv
    cookie = _login(srv)

    status, hdrs, data = _req(
        srv,
        "GET",
        "/media/sample.mp4",
        headers={"Cookie": cookie, "Range": "bytes=-10"},
    )
    assert status == 206
    assert hdrs["content-range"] == "bytes 90-99/100"
    assert data == bytes(range(90, 100))

    status_h, hdrs_h, data_h = _req(srv, "HEAD", "/media/sample.mp4", headers={"Cookie": cookie})
    assert status_h == 200
    assert hdrs_h["content-length"] == "100"
    assert data_h == b""

    status_bad, hdrs_bad, _ = _req(
        srv,
        "GET",
        "/media/sample.mp4",
        headers={"Cookie": cookie, "Range": "bytes=500-600"},
    )
    assert status_bad == 416
    assert hdrs_bad["content-range"] == "bytes */100"


def test_duplicate_slug_increments_filename(portal_srv):
    srv, tmp_path = portal_srv
    cookie = _login(srv)
    hdrs = {"Cookie": cookie, "Content-Type": "application/json"}

    s1, _, b1 = _req(srv, "POST", "/api/drop", body=json.dumps({"slug": "volcano", "text": "v1"}).encode(), headers=hdrs)
    s2, _, b2 = _req(srv, "POST", "/api/drop", body=json.dumps({"slug": "volcano", "text": "v2"}).encode(), headers=hdrs)
    assert s1 == 200 and json.loads(b1)["file"] == "volcano.md"
    assert s2 == 200 and json.loads(b2)["file"] == "volcano_2.md"
    assert (tmp_path / "Inputs" / "volcano.md").read_text(encoding="utf-8") == "v1\n"
    assert (tmp_path / "Inputs" / "volcano_2.md").read_text(encoding="utf-8") == "v2\n"


def test_security_headers_logout_and_traversal(portal_srv):
    srv, tmp_path = portal_srv
    cookie = _login(srv)

    status, hdrs, _ = _req(srv, "GET", "/", headers={"Cookie": cookie})
    assert status == 200
    assert hdrs["x-content-type-options"] == "nosniff"
    assert hdrs["x-frame-options"] == "DENY"
    assert hdrs["referrer-policy"] == "no-referrer"
    assert "nonce-" in hdrs["content-security-policy"]

    # Server-side logout revokes the session token
    status_lo, _, _ = _req(srv, "GET", "/logout", headers={"Cookie": cookie})
    assert status_lo == 302
    status_after, _, _ = _req(srv, "GET", "/api/status", headers={"Cookie": cookie})
    assert status_after == 401

    # Traversal & symlink protection
    outside = tmp_path / "secret.txt"
    outside.write_text("nope", encoding="utf-8")
    link = tmp_path / "Exports" / "link.mp4"
    try:
        link.symlink_to(outside)
    except OSError:
        link = None

    assert phone_portal.safe_child(tmp_path / "Exports", "../secret.txt") is None
    assert phone_portal.safe_child(tmp_path / "Exports", "%2e%2e/secret.txt") is None
    assert phone_portal.safe_child(tmp_path / "Exports", r"..\secret.txt") is None
    if link is not None:
        assert phone_portal.safe_child(tmp_path / "Exports", "link.mp4") is None


def test_parse_range_header_unit_cases():
    assert phone_portal.parse_range_header(None, 100) == (200, 0, 99)
    assert phone_portal.parse_range_header("bytes=-10", 100) == (206, 90, 99)
    assert phone_portal.parse_range_header("bytes=-250", 100) == (206, 0, 99)
    assert phone_portal.parse_range_header("bytes=0-49", 100) == (206, 0, 49)
    assert phone_portal.parse_range_header("bytes=60-", 100) == (206, 60, 99)
    assert phone_portal.parse_range_header("bytes=100-110", 100)[0] == 416
    assert phone_portal.parse_range_header("bytes=50-10", 100)[0] == 416
    assert phone_portal.parse_range_header("bytes=-", 100)[0] == 416
    assert phone_portal.parse_range_header("items=0-5", 100)[0] == 416


def test_wp16_job_queue_serialization_and_validation(tmp_path: Path):
    import threading

    active_count = 0
    max_concurrent = 0
    lock = threading.Lock()

    def fake_runner(job, progress):
        nonlocal active_count, max_concurrent
        with lock:
            active_count += 1
            max_concurrent = max(max_concurrent, active_count)
        progress("3D Scene", 50, "rendering")
        time.sleep(0.08)
        out = []
        for lang in job["langs"]:
            mp4 = tmp_path / "Exports" / f"{job['slug']}_{lang}.mp4"
            th = tmp_path / "Exports" / f"{job['slug']}_{lang}_thumb.png"
            mp4.write_bytes(b"MP4")
            th.write_bytes(b"\x89PNG\r\n\x1a\n")
            out.append({"lang": lang, "video": mp4.name, "thumb": th.name})
        with lock:
            active_count -= 1
        return out

    (tmp_path / "Workspace").mkdir(parents=True, exist_ok=True)
    (tmp_path / "Exports").mkdir(parents=True, exist_ok=True)
    (tmp_path / "Workspace" / ".portal_pin").write_text("4242\n", encoding="utf-8")
    srv = phone_portal.PortalServer(
        ("127.0.0.1", 0),
        phone_portal.PortalHandler,
        studio_root=tmp_path,
        pin_digits=4,
        failure_delay_s=0.0,
        job_runner=fake_runner,
    )
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        cookie = _login(srv)
        hdrs = {"Cookie": cookie, "Content-Type": "application/json"}

        # Reject invalid aspect / resolution cleanly
        s_bad, _, _ = _req(
            srv,
            "POST",
            "/api/jobs",
            body=json.dumps({"slug": "bad", "script": "hello", "aspect": "4:3"}).encode(),
            headers=hdrs,
        )
        assert s_bad == 400

        # Enqueue two back-to-back jobs and confirm single-worker lock keeps max_concurrent == 1
        s1, _, b1 = _req(
            srv,
            "POST",
            "/api/jobs",
            body=json.dumps({
                "slug": "abyss_1",
                "script": "Hello world script",
                "langs": ["en"],
                "resolution": "1080p",
                "aspect": "16:9",
            }).encode(),
            headers=hdrs,
        )
        s2, _, b2 = _req(
            srv,
            "POST",
            "/api/jobs",
            body=json.dumps({
                "slug": "abyss_2",
                "script": "Second topic",
                "langs": ["en", "te"],
                "resolution": "720p",
                "aspect": "9:16",
            }).encode(),
            headers=hdrs,
        )
        assert s1 == 202 and s2 == 202
        j1 = json.loads(b1)["job"]["job_id"]
        j2 = json.loads(b2)["job"]["job_id"]

        deadline = time.time() + 5.0
        while time.time() < deadline:
            _, _, sj = _req(srv, "GET", f"/api/jobs/{j2}", headers={"Cookie": cookie})
            rec2 = json.loads(sj)["job"]
            if rec2["state"] == "completed":
                break
            time.sleep(0.05)

        _, _, sj1 = _req(srv, "GET", f"/api/jobs/{j1}", headers={"Cookie": cookie})
        rec1 = json.loads(sj1)["job"]
        assert rec1["state"] == "completed" and rec1["progress"] == 100, rec1
        assert rec1["resolution"] == "1080p" and rec1["aspect"] == "16:9", rec1
        assert rec2["state"] == "completed" and rec2["progress"] == 100, rec2
        assert max_concurrent == 1

        # UI contains Green-Space controls, Beta badges, HTTP clipboard fallback, and zero inline onclick=
        _, _, page = _req(srv, "GET", "/", headers={"Cookie": cookie})
        html_txt = page.decode("utf-8")
        assert "DoOrDie Green-Space Studio" in html_txt
        assert "Beta" in html_txt
        assert "execCommand" in html_txt
        assert "onclick=" not in html_txt.lower()
    finally:
        srv.shutdown()
        srv.server_close()


def test_wp17_thumbnails_and_metadata_endpoints(portal_srv):
    srv, tmp_path = portal_srv
    (tmp_path / "Exports").mkdir(parents=True, exist_ok=True)
    ep_dir = tmp_path / "Workspace" / "mariana_bedroom"
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "metadata_en.json").write_text(
        json.dumps({
            "lang": "en",
            "title": "Mariana Bedroom #Shorts",
            "description": "Deep sea physics.",
            "tags": ["Mariana", "Shorts"],
            "instagram_caption": "Deep sea! #Reels",
        }),
        encoding="utf-8",
    )
    (tmp_path / "Exports" / "mariana_bedroom_en.mp4").write_bytes(b"FAKE_MP4")
    png_bytes = b"\x89PNG\r\n\x1a\nfake_png_payload"
    (tmp_path / "Exports" / "mariana_bedroom_en_thumb.png").write_bytes(png_bytes)

    # Unauthenticated blocked cleanly
    s_unauth_m, _, _ = _req(srv, "GET", "/api/metadata/mariana_bedroom/en")
    s_unauth_t, _, _ = _req(srv, "GET", "/thumb/mariana_bedroom_en_thumb.png")
    assert s_unauth_m == 401 and s_unauth_t == 401

    cookie = _login(srv)
    s_st, _, b_st = _req(srv, "GET", "/api/status", headers={"Cookie": cookie})
    assert s_st == 200
    exports = json.loads(b_st)["exports"]
    assert exports[0]["thumb"] == "mariana_bedroom_en_thumb.png"
    assert exports[0]["slug"] == "mariana_bedroom"

    s_meta, _, b_meta = _req(srv, "GET", "/api/metadata/mariana_bedroom/en", headers={"Cookie": cookie})
    assert s_meta == 200
    meta = json.loads(b_meta)
    assert meta["title"] == "Mariana Bedroom #Shorts"
    assert meta["tags_csv"] == "Mariana, Shorts"
    assert meta["instagram_caption"] == "Deep sea! #Reels"

    # Bad slug traversal rejected
    s_bad, _, _ = _req(srv, "GET", "/api/metadata/..%2Fsecret/en", headers={"Cookie": cookie})
    assert s_bad == 400

    s_th, hdr_th, d_th = _req(srv, "GET", "/download/mariana_bedroom_en_thumb.png", headers={"Cookie": cookie})
    assert s_th == 200
    assert d_th == png_bytes
    assert "attachment" in hdr_th["content-disposition"]
    assert "image/png" in hdr_th["content-type"]
