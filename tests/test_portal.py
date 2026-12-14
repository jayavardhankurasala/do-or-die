"""Regression & hardening tests for Workspace/phone_portal.py."""

import http.client
import json
import threading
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
