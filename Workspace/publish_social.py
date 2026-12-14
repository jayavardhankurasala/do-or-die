#!/usr/bin/env python3
"""Official API trilingual publisher for YouTube Shorts (3 channels) and Instagram Reels (3 accounts)."""

import argparse
import datetime
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

WORKSPACE_DIR = Path(__file__).resolve().parent
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))
from lib.config import ALL_LANGS, resolve_target_langs  # noqa: E402
from lib.paths import DOORDIE_ROOT  # noqa: E402
from lib.schemas import validate_json  # noqa: E402

STUDIO_ROOT = DOORDIE_ROOT
EXPORTS_DIR = STUDIO_ROOT / "Exports"
SECRETS_DIR = WORKSPACE_DIR / "secrets"
CONFIG_FILE = SECRETS_DIR / "social_config.json"
EXAMPLE_CONFIG_FILE = SECRETS_DIR / "social_config.example.json"
AUTOMATION_LOG = WORKSPACE_DIR / "automation_log.md"

YT_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
VALID_LANGS = ("en", "hi", "te")
VALID_PLATFORMS = ("youtube", "instagram")
PLATFORM_MAX_DURATION_S = {"youtube": 180.0, "instagram": 90.0}
IST = ZoneInfo("Asia/Kolkata")


def redact_secrets(text: str) -> str:
    """Strip Bearer tokens, access_token query params, and OAuth secrets from error/log text."""
    out = re.sub(r"(access_token=)[^&\s\"']+", r"\1[REDACTED]", str(text))
    out = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1[REDACTED]", out, flags=re.IGNORECASE)
    return out


def atomic_write_secret(path: Path, content: str) -> None:
    """Atomically write secret JSON/token file and restrict permissions to 0600 on POSIX."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        if os.name == "posix":
            os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def _call_with_retry(fn, max_attempts: int = 4, base_delay: float = 1.0):
    """Retry transient 429 and 5xx HTTP/Google API errors with exponential backoff + jitter."""
    last_exc = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except requests.HTTPError as exc:
            last_exc = exc
            resp = exc.response
            status = resp.status_code if resp is not None else 0
            if status not in (429, 500, 502, 503, 504) or attempt == max_attempts - 1:
                raise requests.HTTPError(redact_secrets(str(exc)), response=resp) from None
            retry_after = None
            if resp is not None and resp.headers.get("Retry-After"):
                try:
                    retry_after = float(resp.headers["Retry-After"])
                except ValueError:
                    retry_after = None
            delay = retry_after if retry_after is not None else (base_delay * (2**attempt) + random.uniform(0.0, 0.35))
            time.sleep(delay)
        except Exception as exc:
            last_exc = exc
            resp = getattr(exc, "resp", None)
            status = getattr(resp, "status", 0)
            if status not in (429, 500, 502, 503, 504) or attempt == max_attempts - 1:
                raise
            delay = base_delay * (2**attempt) + random.uniform(0.0, 0.35)
            time.sleep(delay)
    raise last_exc  # pragma: no cover


def load_config(allow_example_in_dry_run: bool = False) -> tuple[dict, bool]:
    if CONFIG_FILE.exists():
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        validate_json(cfg, "social_config.schema.json", context="social_config")
        return cfg, False
    if allow_example_in_dry_run and EXAMPLE_CONFIG_FILE.exists():
        cfg = json.loads(EXAMPLE_CONFIG_FILE.read_text(encoding="utf-8"))
        validate_json(cfg, "social_config.schema.json", context="social_config.example")
        return cfg, True
    raise FileNotFoundError(
        f"Missing {CONFIG_FILE}. Copy {EXAMPLE_CONFIG_FILE} to {CONFIG_FILE} and fill in your credentials."
    )


def auth_youtube(lang: str) -> None:
    if lang not in VALID_LANGS:
        raise ValueError(f"Unsupported lang '{lang}'. Expected one of {VALID_LANGS}.")
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    cfg, _ = load_config(allow_example_in_dry_run=False)
    yt_cfg = cfg["youtube"]
    ch_cfg = yt_cfg["channels"][lang]
    secrets_path = Path(yt_cfg["client_secrets_file"])
    if not secrets_path.exists():
        raise FileNotFoundError(f"Missing YouTube OAuth client secrets file: {secrets_path}")
    token_path = Path(ch_cfg["token_file"])

    flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), YT_SCOPES)
    creds = flow.run_local_server(port=0)

    yt = build("youtube", "v3", credentials=creds)
    resp = yt.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items", [])
    ch_title = items[0]["snippet"]["title"] if items else "Unknown"
    ch_id = items[0]["id"] if items else "Unknown"
    expected_ch_id = (ch_cfg.get("channel_id") or "").strip()
    if expected_ch_id and ch_id != expected_ch_id:
        raise ValueError(
            f"Authorized channel ID '{ch_id}' ({ch_title}) does not match configured "
            f"channel_id '{expected_ch_id}' for '{lang}'. Refusing to save token."
        )

    atomic_write_secret(token_path, creds.to_json())
    print(f"[OK] Saved YouTube OAuth token for '{lang}' -> {token_path} (Channel: {ch_title} [{ch_id}])")


def get_yt_credentials(ch_cfg: dict):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    token_path = Path(ch_cfg["token_file"])
    if not token_path.exists():
        raise FileNotFoundError(
            f"Missing YouTube token: {token_path}. Run --auth-yt {ch_cfg['default_audio_language']} first."
        )
    creds = Credentials.from_authorized_user_file(str(token_path), YT_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        atomic_write_secret(token_path, creds.to_json())
    return creds


def drive_view_to_direct_url(url: str) -> str:
    m = re.search(r"/file/d/([A-Za-z0-9_-]+)", url)
    if m:
        return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    return url


def find_drive_url_in_log(slug: str, lang: str) -> str | None:
    if not AUTOMATION_LOG.exists():
        return None
    text = AUTOMATION_LOG.read_text(encoding="utf-8", errors="replace")
    pat = re.compile(rf"{re.escape(slug)}_{re.escape(lang)}\.mp4[^\n]*(https://drive\.google\.com/\S+)")
    m = pat.search(text)
    if m:
        return m.group(1).rstrip("| )`")
    return None


def probe_video_constraints(mp4_path: Path, platforms: list[str]) -> dict:
    """Validate 9:16 aspect ratio and per-platform duration limits via ffprobe when available."""
    if not shutil.which("ffprobe"):
        return {"probed": False}
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height:format=duration",
            "-of",
            "json",
            str(mp4_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {mp4_path}: {res.stderr.strip()}")
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams") or []
    if not streams:
        raise ValueError(f"No video stream found in {mp4_path}")
    w = int(streams[0]["width"])
    h = int(streams[0]["height"])
    ratio = w / max(1, h)
    if abs(ratio - (9.0 / 16.0)) > 0.03:
        raise ValueError(f"Video {mp4_path.name} must be 9:16 vertical (got {w}x{h})")
    dur = float(data.get("format", {}).get("duration") or 0.0)
    for plat in platforms:
        max_dur = PLATFORM_MAX_DURATION_S.get(plat)
        if max_dur and dur > max_dur:
            raise ValueError(f"Video {mp4_path.name} duration {dur:.2f}s exceeds {plat} limit of {max_dur:.0f}s")
    return {"probed": True, "width": w, "height": h, "duration_s": round(dur, 3)}


def check_ig_video_url_reachable(url: str) -> None:
    """Verify HTTPS Instagram video_url responds with non-HTML video bytes (detect Drive virus-scan pages)."""
    if not url.startswith("https://"):
        raise ValueError(f"Instagram Reels requires an HTTPS video_url (got {redact_secrets(url)!r})")

    def _probe():
        r = requests.head(url, allow_redirects=True, timeout=15)
        r.raise_for_status()
        return r

    resp = _call_with_retry(_probe)
    ctype = (resp.headers.get("Content-Type") or "").lower()
    if "text/html" in ctype:
        raise ValueError(
            "Instagram video_url returned text/html (likely Google Drive virus-scan interstitial) "
            "instead of raw video bytes"
        )
    if not ctype or "application/octet-stream" in ctype or "drive.google.com/uc" in url:
        # Double-check first bytes with a tiny Range GET if header was ambiguous or Drive download URL
        def _peek():
            gr = requests.get(url, headers={"Range": "bytes=0-1023"}, allow_redirects=True, timeout=15)
            gr.raise_for_status()
            return gr

        peek = _call_with_retry(_peek)
        pct = (peek.headers.get("Content-Type") or "").lower()
        body_head = (peek.text or "")[:512].lower()
        if "text/html" in pct or "<html" in body_head or "virus scan warning" in body_head:
            raise ValueError(
                "Instagram video_url returned Google Drive HTML virus-scan interstitial instead of MP4 media"
            )


def load_and_validate_slot(
    slug: str,
    lang: str,
    platforms: list[str] | None = None,
    allow_missing_media: bool = False,
) -> dict:
    mp4_path = EXPORTS_DIR / f"{slug}_{lang}.mp4"
    meta_path = WORKSPACE_DIR / slug / f"metadata_{lang}.json"
    if not allow_missing_media and (not mp4_path.exists() or mp4_path.stat().st_size == 0):
        raise FileNotFoundError(f"[{lang}] Missing or empty export MP4: {mp4_path}")
    if not meta_path.exists():
        raise FileNotFoundError(f"[{lang}] Missing localized metadata JSON: {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    validate_json(meta, "metadata.schema.json", context=f"metadata_{lang}")
    if meta.get("lang") and meta["lang"] != lang:
        raise ValueError(
            f"[{lang}] Cross-post safety block: metadata lang='{meta['lang']}' does not match slot '{lang}'."
        )

    title = (meta.get("title") or "").strip()
    if not title or len(title) > 100:
        raise ValueError(f"[{lang}] YouTube title must be 1..100 chars (got {len(title)}): {title!r}")
    if "#shorts" not in title.lower():
        raise ValueError(f"[{lang}] YouTube Shorts title must contain #Shorts: {title!r}")

    desc = (meta.get("description") or "").strip()
    if len(desc.encode("utf-8")) > 5000:
        raise ValueError(f"[{lang}] YouTube description exceeds 5,000 bytes ({len(desc.encode('utf-8'))} B)")
    tags = meta.get("tags") or []
    tags_char_len = sum(len(str(t)) for t in tags) + max(0, len(tags) - 1)
    if tags_char_len > 500:
        raise ValueError(f"[{lang}] YouTube tags exceed 500 characters ({tags_char_len} chars)")

    ig_caption = (meta.get("instagram_caption") or "").strip()
    if not desc or not ig_caption:
        raise ValueError(f"[{lang}] Both 'description' and 'instagram_caption' must be non-empty in {meta_path}")

    probe_info = {}
    if mp4_path.exists() and mp4_path.stat().st_size > 0:
        probe_info = probe_video_constraints(mp4_path, platforms or ["youtube", "instagram"])

    raw_video_url = meta.get("video_url") or meta.get("drive_url") or find_drive_url_in_log(slug, lang) or ""
    ig_video_url = drive_view_to_direct_url(raw_video_url) if raw_video_url else ""

    contains_synthetic_media = meta.get("contains_synthetic_media")
    if contains_synthetic_media is not None and not isinstance(contains_synthetic_media, bool):
        raise ValueError(f"[{lang}] 'contains_synthetic_media' must be boolean if provided")

    return {
        "lang": lang,
        "mp4_path": mp4_path,
        "mp4_size_mb": round(mp4_path.stat().st_size / (1024 * 1024), 2) if mp4_path.exists() else 0.0,
        "probe": probe_info,
        "meta_path": meta_path,
        "title": title,
        "description": desc,
        "tags": tags,
        "instagram_caption": ig_caption,
        "raw_drive_url": raw_video_url,
        "ig_video_url": ig_video_url,
        "contains_synthetic_media": contains_synthetic_media,
    }


def load_publish_state(slug: str) -> dict:
    state_path = WORKSPACE_DIR / slug / "publish_state.json"
    if state_path.exists():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {}


def save_publish_state(slug: str, state: dict) -> None:
    state_path = WORKSPACE_DIR / slug / "publish_state.json"
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def upload_youtube(slot: dict, ch_cfg: dict, privacy: str) -> dict:
    if ch_cfg.get("default_audio_language") != slot["lang"]:
        raise ValueError(
            f"Channel language mismatch: slot={slot['lang']} vs config={ch_cfg.get('default_audio_language')}"
        )
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    creds = get_yt_credentials(ch_cfg)
    yt = build("youtube", "v3", credentials=creds)
    status_body = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
    }
    if slot.get("contains_synthetic_media") is not None:
        status_body["containsSyntheticMedia"] = slot["contains_synthetic_media"]
    body = {
        "snippet": {
            "title": slot["title"],
            "description": slot["description"],
            "tags": slot["tags"],
            "categoryId": str(ch_cfg.get("category_id", "28")),
            "defaultAudioLanguage": slot["lang"],
        },
        "status": status_body,
    }
    media = MediaFileUpload(str(slot["mp4_path"]), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = _call_with_retry(req.next_chunk)
    vid_id = resp["id"]
    return {"video_id": vid_id, "url": f"https://youtube.com/shorts/{vid_id}"}


def upload_instagram_reel(slot: dict, ig_cfg: dict, graph_ver: str) -> dict:
    ig_user_id = ig_cfg.get("ig_user_id", "")
    token = ig_cfg.get("access_token", "")
    if not ig_user_id or str(ig_user_id).startswith("YOUR_") or not token or str(token).startswith("YOUR_"):
        raise ValueError(f"[{slot['lang']}] Instagram credentials not configured in {CONFIG_FILE}")
    check_ig_video_url_reachable(slot["ig_video_url"])

    base = f"https://graph.facebook.com/{graph_ver}"
    auth_headers = {"Authorization": f"Bearer {token}"}

    def _create():
        r = requests.post(
            f"{base}/{ig_user_id}/media",
            headers=auth_headers,
            data={
                "media_type": "REELS",
                "video_url": slot["ig_video_url"],
                "caption": slot["instagram_caption"],
                "share_to_feed": "true" if ig_cfg.get("share_to_feed", True) else "false",
            },
            timeout=30,
        )
        r.raise_for_status()
        return r

    create_resp = _call_with_retry(_create)
    creation_id = create_resp.json()["id"]

    # Poll container processing status (token strictly in Authorization header, never in URL query params)
    for _ in range(36):
        def _poll():
            r = requests.get(
                f"{base}/{creation_id}",
                headers=auth_headers,
                params={"fields": "status_code,status"},
                timeout=20,
            )
            r.raise_for_status()
            return r

        st_resp = _call_with_retry(_poll)
        st_data = st_resp.json()
        code = st_data.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(redact_secrets(f"Instagram container {creation_id} failed: {st_data}"))
        time.sleep(5)
    else:
        raise TimeoutError(f"Timed out waiting for Instagram container {creation_id}")

    def _publish_media():
        r = requests.post(
            f"{base}/{ig_user_id}/media_publish",
            headers=auth_headers,
            data={"creation_id": creation_id},
            timeout=30,
        )
        r.raise_for_status()
        return r

    pub_resp = _call_with_retry(_publish_media)
    media_id = pub_resp.json()["id"]
    return {"creation_id": creation_id, "reel_id": media_id}


def append_publish_log(slug: str, results: list[dict]) -> None:
    if not results:
        return
    ts = datetime.datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")
    AUTOMATION_LOG.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"\n## Publish Run: `{slug}` ({ts})\n"]
    for r in results:
        detail = redact_secrets(r["detail"])
        lines.append(f"- `{r['lang']}` / `{r['platform']}` -> `{r['status']}` | {detail}\n")
    with AUTOMATION_LOG.open("a", encoding="utf-8") as f:
        f.writelines(lines)


def publish(
    slug: str,
    langs: list[str],
    platforms: list[str],
    privacy_override: str | None,
    dry_run: bool,
    force: bool = False,
    check_urls: bool = False,
    allow_missing_media: bool = False,
) -> list[dict]:
    cfg, using_example = load_config(allow_example_in_dry_run=dry_run)
    yt_root = cfg["youtube"]
    ig_root = cfg["instagram"]
    graph_ver = ig_root.get("graph_api_version", "v21.0")
    state = load_publish_state(slug) if not dry_run else {}

    results: list[dict] = []
    any_failed = False

    for lang in langs:
        try:
            slot = load_and_validate_slot(
                slug, lang, platforms=platforms, allow_missing_media=allow_missing_media
            )
        except Exception as exc:
            any_failed = True
            err_msg = redact_secrets(str(exc))
            entry = {"lang": lang, "platform": "slot_validation", "status": "FAILED", "detail": err_msg}
            results.append(entry)
            if not dry_run:
                append_publish_log(slug, [entry])
            print(f"[FAIL][{lang}] {err_msg}")
            continue

        for plat in platforms:
            slot_key = f"{lang}:{plat}"
            if not dry_run and not force and slot_key in state:
                entry = {
                    "lang": lang,
                    "platform": plat,
                    "status": "SKIPPED_ALREADY_PUBLISHED",
                    "detail": state[slot_key].get("detail", ""),
                }
                results.append(entry)
                print(f"[SKIP][{plat.upper()}][{lang}] Already published ({entry['detail']})")
                continue

            try:
                if plat == "youtube":
                    ch_cfg = yt_root["channels"][lang]
                    if ch_cfg.get("default_audio_language") != lang:
                        raise ValueError(
                            f"Safety check failed: YT channel for '{lang}' has language "
                            f"'{ch_cfg.get('default_audio_language')}'"
                        )
                    privacy = privacy_override or ch_cfg.get("default_privacy", "private")
                    if dry_run:
                        token_exists = Path(ch_cfg["token_file"]).exists()
                        cfg_state = (
                            "EXAMPLE_TEMPLATE"
                            if using_example
                            else ("TOKEN_READY" if token_exists else "TOKEN_MISSING")
                        )
                        payload_preview = {
                            "channel": ch_cfg.get("channel_label"),
                            "file": str(slot["mp4_path"]),
                            "size_mb": slot["mp4_size_mb"],
                            "title": slot["title"],
                            "title_len": len(slot["title"]),
                            "privacy": privacy,
                            "categoryId": str(ch_cfg.get("category_id", "28")),
                            "defaultAudioLanguage": lang,
                            "containsSyntheticMedia": slot.get("contains_synthetic_media"),
                            "config_status": cfg_state,
                        }
                        detail = json.dumps(payload_preview, ensure_ascii=False)
                        print(f"[DRY-RUN][YT][{lang}] {detail}")
                        results.append({"lang": lang, "platform": "youtube", "status": "DRY_RUN_OK", "detail": detail})
                    else:
                        res = upload_youtube(slot, ch_cfg, privacy)
                        print(f"[LIVE][YT][{lang}] Uploaded -> {res['url']}")
                        entry = {"lang": lang, "platform": "youtube", "status": "PUBLISHED", "detail": res["url"]}
                        results.append(entry)
                        state[slot_key] = {
                            "status": "PUBLISHED",
                            "detail": res["url"],
                            "video_id": res["video_id"],
                            "ts": datetime.datetime.now(IST).isoformat(),
                        }
                        save_publish_state(slug, state)
                        append_publish_log(slug, [entry])

                elif plat == "instagram":
                    ig_cfg = ig_root["accounts"][lang]
                    if dry_run:
                        if check_urls and slot["ig_video_url"]:
                            check_ig_video_url_reachable(slot["ig_video_url"])
                        has_creds = not str(ig_cfg.get("ig_user_id", "")).startswith("YOUR_")
                        cfg_state = (
                            "EXAMPLE_TEMPLATE"
                            if using_example
                            else ("CREDS_READY" if has_creds else "CREDS_MISSING")
                        )
                        payload_preview = {
                            "account": ig_cfg.get("account_label"),
                            "endpoint": f"https://graph.facebook.com/{graph_ver}/{ig_cfg.get('ig_user_id')}/media",
                            "media_type": "REELS",
                            "video_url": slot["ig_video_url"] or "MISSING_HTTPS_VIDEO_URL",
                            "share_to_feed": bool(ig_cfg.get("share_to_feed", True)),
                            "caption_chars": len(slot["instagram_caption"]),
                            "contains_synthetic_media_requested": slot.get("contains_synthetic_media"),
                            "synthetic_media_api_note": (
                                "Meta Graph API media_type=REELS has no synthetic-media API field; "
                                "disclose via C2PA/in-app AI toggle"
                            ),
                            "url_warning": (
                                "drive_uc_interstitial_risk"
                                if "drive.google.com/uc" in (slot["ig_video_url"] or "")
                                else None
                            ),
                            "config_status": cfg_state,
                        }
                        detail = json.dumps(payload_preview, ensure_ascii=False)
                        print(f"[DRY-RUN][IG][{lang}] {detail}")
                        results.append({"lang": lang, "platform": "instagram", "status": "DRY_RUN_OK", "detail": detail})
                    else:
                        res = upload_instagram_reel(slot, ig_cfg, graph_ver)
                        detail = f"reel_id={res['reel_id']}"
                        print(f"[LIVE][IG][{lang}] Published Reel ID -> {res['reel_id']}")
                        entry = {"lang": lang, "platform": "instagram", "status": "PUBLISHED", "detail": detail}
                        results.append(entry)
                        state[slot_key] = {
                            "status": "PUBLISHED",
                            "detail": detail,
                            "reel_id": res["reel_id"],
                            "ts": datetime.datetime.now(IST).isoformat(),
                        }
                        save_publish_state(slug, state)
                        append_publish_log(slug, [entry])
            except Exception as exc:
                any_failed = True
                err_msg = redact_secrets(str(exc))
                entry = {"lang": lang, "platform": plat, "status": "FAILED", "detail": err_msg}
                results.append(entry)
                if not dry_run:
                    append_publish_log(slug, [entry])
                print(f"[FAIL][{plat.upper()}][{lang}] {err_msg}")

    if any_failed:
        raise RuntimeError("One or more publish slots failed; see automation_log.md for per-slot details.")
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Trilingual official publisher for YouTube Shorts and Instagram Reels.")
    ap.add_argument("--auth-yt", choices=VALID_LANGS, help="Run one-time OAuth flow for YouTube channel (en|hi|te).")
    ap.add_argument("--publish", metavar="SLUG", help="Slug to publish (reads Exports/<slug>_<lang>.mp4).")
    ap.add_argument("--langs", default=None, help="Comma-separated languages (default: ENABLED_LANGS from lib/config.py).")
    ap.add_argument("--all-langs", action="store_true", help="Override ENABLED_LANGS and run all languages (en,hi,te).")
    ap.add_argument("--platforms", default="youtube,instagram", help="Comma-separated platforms (default: youtube,instagram).")
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), help="Override YouTube privacyStatus.")
    ap.add_argument("--dry-run", action="store_true", help="Validate files, metadata, routing, and payloads without uploading.")
    ap.add_argument("--force", action="store_true", help="Re-publish slots already recorded in publish_state.json.")
    ap.add_argument("--check-urls", action="store_true", help="Probe HTTPS Instagram video URLs during --dry-run.")
    ap.add_argument("--allow-missing-media", action="store_true", help="Allow missing MP4 files during CI --dry-run.")

    args = ap.parse_args()
    if args.auth_yt:
        auth_youtube(args.auth_yt)
        return 0
    if args.publish:
        langs = resolve_target_langs(args.langs, all_langs=args.all_langs)
        plats = [x.strip() for x in args.platforms.split(",") if x.strip()]
        for lang_code in langs:
            if lang_code not in ALL_LANGS:
                raise ValueError(f"Invalid lang: {lang_code}")
        for plat in plats:
            if plat not in VALID_PLATFORMS:
                raise ValueError(f"Invalid platform: {plat}")
        try:
            publish(
                args.publish,
                langs,
                plats,
                args.privacy,
                args.dry_run,
                force=args.force,
                check_urls=args.check_urls,
                allow_missing_media=args.allow_missing_media,
            )
            return 0
        except Exception as exc:
            print(redact_secrets(str(exc)), file=sys.stderr)
            return 1
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
