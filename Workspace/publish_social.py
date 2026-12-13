#!/usr/bin/env python3
"""Official API trilingual publisher for YouTube Shorts (3 channels) and Instagram Reels (3 accounts)."""

import argparse
import datetime
import json
import re
import sys
import time
from pathlib import Path

import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

STUDIO_ROOT = Path(r"E:\doordie")
EXPORTS_DIR = STUDIO_ROOT / "Exports"
WORKSPACE_DIR = STUDIO_ROOT / "Workspace"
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


def load_config(allow_example_in_dry_run: bool = False) -> tuple[dict, bool]:
    if CONFIG_FILE.exists():
        return json.loads(CONFIG_FILE.read_text(encoding="utf-8")), False
    if allow_example_in_dry_run and EXAMPLE_CONFIG_FILE.exists():
        return json.loads(EXAMPLE_CONFIG_FILE.read_text(encoding="utf-8")), True
    raise FileNotFoundError(
        f"Missing {CONFIG_FILE}. Copy {EXAMPLE_CONFIG_FILE} to {CONFIG_FILE} and fill in your credentials."
    )


def auth_youtube(lang: str):
    if lang not in VALID_LANGS:
        raise ValueError(f"Unsupported lang '{lang}'. Expected one of {VALID_LANGS}.")
    cfg, _ = load_config(allow_example_in_dry_run=False)
    yt_cfg = cfg["youtube"]
    ch_cfg = yt_cfg["channels"][lang]
    secrets_path = Path(yt_cfg["client_secrets_file"])
    if not secrets_path.exists():
        raise FileNotFoundError(f"Missing YouTube OAuth client secrets file: {secrets_path}")
    token_path = Path(ch_cfg["token_file"])
    token_path.parent.mkdir(parents=True, exist_ok=True)

    flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), YT_SCOPES)
    creds = flow.run_local_server(port=0)
    token_path.write_text(creds.to_json(), encoding="utf-8")

    yt = build("youtube", "v3", credentials=creds)
    resp = yt.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items", [])
    ch_title = items[0]["snippet"]["title"] if items else "Unknown"
    ch_id = items[0]["id"] if items else "Unknown"
    print(f"[OK] Saved YouTube OAuth token for '{lang}' -> {token_path} (Channel: {ch_title} [{ch_id}])")


def get_yt_credentials(ch_cfg: dict) -> Credentials:
    token_path = Path(ch_cfg["token_file"])
    if not token_path.exists():
        raise FileNotFoundError(f"Missing YouTube token: {token_path}. Run --auth-yt {ch_cfg['default_audio_language']} first.")
    creds = Credentials.from_authorized_user_file(str(token_path), YT_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        token_path.write_text(creds.to_json(), encoding="utf-8")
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


def load_and_validate_slot(slug: str, lang: str) -> dict:
    mp4_path = EXPORTS_DIR / f"{slug}_{lang}.mp4"
    meta_path = WORKSPACE_DIR / slug / f"metadata_{lang}.json"
    if not mp4_path.exists() or mp4_path.stat().st_size == 0:
        raise FileNotFoundError(f"[{lang}] Missing or empty export MP4: {mp4_path}")
    if not meta_path.exists():
        raise FileNotFoundError(f"[{lang}] Missing localized metadata JSON: {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if meta.get("lang") and meta["lang"] != lang:
        raise ValueError(f"[{lang}] Cross-post safety block: metadata lang='{meta['lang']}' does not match slot '{lang}'.")

    title = (meta.get("title") or "").strip()
    if not title or len(title) > 100:
        raise ValueError(f"[{lang}] YouTube title must be 1..100 chars (got {len(title)}): {title!r}")
    if "#shorts" not in title.lower():
        raise ValueError(f"[{lang}] YouTube Shorts title must contain #Shorts: {title!r}")

    desc = (meta.get("description") or "").strip()
    tags = meta.get("tags") or []
    ig_caption = (meta.get("instagram_caption") or "").strip()
    if not desc or not ig_caption:
        raise ValueError(f"[{lang}] Both 'description' and 'instagram_caption' must be non-empty in {meta_path}")

    raw_video_url = meta.get("video_url") or meta.get("drive_url") or find_drive_url_in_log(slug, lang) or ""
    ig_video_url = drive_view_to_direct_url(raw_video_url) if raw_video_url else ""

    return {
        "lang": lang,
        "mp4_path": mp4_path,
        "mp4_size_mb": round(mp4_path.stat().st_size / (1024 * 1024), 2),
        "meta_path": meta_path,
        "title": title,
        "description": desc,
        "tags": tags,
        "instagram_caption": ig_caption,
        "raw_drive_url": raw_video_url,
        "ig_video_url": ig_video_url,
    }


def upload_youtube(slot: dict, ch_cfg: dict, privacy: str) -> dict:
    if ch_cfg.get("default_audio_language") != slot["lang"]:
        raise ValueError(f"Channel language mismatch: slot={slot['lang']} vs config={ch_cfg.get('default_audio_language')}")
    creds = get_yt_credentials(ch_cfg)
    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": slot["title"],
            "description": slot["description"],
            "tags": slot["tags"],
            "categoryId": str(ch_cfg.get("category_id", "28")),
            "defaultAudioLanguage": slot["lang"],
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(slot["mp4_path"]), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid_id = resp["id"]
    return {"video_id": vid_id, "url": f"https://youtube.com/shorts/{vid_id}"}


def upload_instagram_reel(slot: dict, ig_cfg: dict, graph_ver: str) -> dict:
    ig_user_id = ig_cfg.get("ig_user_id", "")
    token = ig_cfg.get("access_token", "")
    if not ig_user_id or ig_user_id.startswith("YOUR_") or not token or token.startswith("YOUR_"):
        raise ValueError(f"[{slot['lang']}] Instagram credentials not configured in {CONFIG_FILE}")
    if not slot["ig_video_url"].startswith("https://"):
        raise ValueError(f"[{slot['lang']}] Instagram Reels requires an HTTPS video_url (got {slot['ig_video_url']!r})")

    base = f"https://graph.facebook.com/{graph_ver}"
    create_resp = requests.post(
        f"{base}/{ig_user_id}/media",
        data={
            "media_type": "REELS",
            "video_url": slot["ig_video_url"],
            "caption": slot["instagram_caption"],
            "share_to_feed": "true" if ig_cfg.get("share_to_feed", True) else "false",
            "access_token": token,
        },
        timeout=30,
    )
    create_resp.raise_for_status()
    creation_id = create_resp.json()["id"]

    # Poll container processing status
    for _ in range(36):
        st_resp = requests.get(
            f"{base}/{creation_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=20,
        )
        st_resp.raise_for_status()
        st_data = st_resp.json()
        code = st_data.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram container {creation_id} failed: {st_data}")
        time.sleep(5)
    else:
        raise TimeoutError(f"Timed out waiting for Instagram container {creation_id}")

    pub_resp = requests.post(
        f"{base}/{ig_user_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=30,
    )
    pub_resp.raise_for_status()
    media_id = pub_resp.json()["id"]
    return {"creation_id": creation_id, "reel_id": media_id}


def append_publish_log(slug: str, results: list[dict]):
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M IST")
    lines = [f"\n## Publish Run: `{slug}` ({ts})\n"]
    for r in results:
        lines.append(f"- `{r['lang']}` / `{r['platform']}` -> `{r['status']}` | {r['detail']}\n")
    with AUTOMATION_LOG.open("a", encoding="utf-8") as f:
        f.writelines(lines)


def publish(slug: str, langs: list[str], platforms: list[str], privacy_override: str | None, dry_run: bool):
    cfg, using_example = load_config(allow_example_in_dry_run=dry_run)
    yt_root = cfg["youtube"]
    ig_root = cfg["instagram"]
    graph_ver = ig_root.get("graph_api_version", "v21.0")

    results = []
    for lang in langs:
        slot = load_and_validate_slot(slug, lang)
        for plat in platforms:
            if plat == "youtube":
                ch_cfg = yt_root["channels"][lang]
                if ch_cfg.get("default_audio_language") != lang:
                    raise ValueError(f"Safety check failed: YT channel for '{lang}' has language '{ch_cfg.get('default_audio_language')}'")
                privacy = privacy_override or ch_cfg.get("default_privacy", "private")
                if dry_run:
                    token_exists = Path(ch_cfg["token_file"]).exists()
                    cfg_state = "EXAMPLE_TEMPLATE" if using_example else ("TOKEN_READY" if token_exists else "TOKEN_MISSING")
                    payload_preview = {
                        "channel": ch_cfg.get("channel_label"),
                        "file": str(slot["mp4_path"]),
                        "size_mb": slot["mp4_size_mb"],
                        "title": slot["title"],
                        "title_len": len(slot["title"]),
                        "privacy": privacy,
                        "categoryId": str(ch_cfg.get("category_id", "28")),
                        "defaultAudioLanguage": lang,
                        "config_status": cfg_state,
                    }
                    print(f"[DRY-RUN][YT][{lang}] {json.dumps(payload_preview, ensure_ascii=False)}")
                    results.append({"lang": lang, "platform": "youtube", "status": "DRY_RUN_OK", "detail": json.dumps(payload_preview, ensure_ascii=False)})
                else:
                    res = upload_youtube(slot, ch_cfg, privacy)
                    print(f"[LIVE][YT][{lang}] Uploaded -> {res['url']}")
                    results.append({"lang": lang, "platform": "youtube", "status": "PUBLISHED", "detail": res["url"]})

            elif plat == "instagram":
                ig_cfg = ig_root["accounts"][lang]
                if dry_run:
                    has_creds = not str(ig_cfg.get("ig_user_id", "")).startswith("YOUR_")
                    cfg_state = "EXAMPLE_TEMPLATE" if using_example else ("CREDS_READY" if has_creds else "CREDS_MISSING")
                    payload_preview = {
                        "account": ig_cfg.get("account_label"),
                        "endpoint": f"https://graph.facebook.com/{graph_ver}/{ig_cfg.get('ig_user_id')}/media",
                        "media_type": "REELS",
                        "video_url": slot["ig_video_url"] or "MISSING_HTTPS_VIDEO_URL",
                        "share_to_feed": bool(ig_cfg.get("share_to_feed", True)),
                        "caption_chars": len(slot["instagram_caption"]),
                        "config_status": cfg_state,
                    }
                    print(f"[DRY-RUN][IG][{lang}] {json.dumps(payload_preview, ensure_ascii=False)}")
                    results.append({"lang": lang, "platform": "instagram", "status": "DRY_RUN_OK", "detail": json.dumps(payload_preview, ensure_ascii=False)})
                else:
                    res = upload_instagram_reel(slot, ig_cfg, graph_ver)
                    print(f"[LIVE][IG][{lang}] Published Reel ID -> {res['reel_id']}")
                    results.append({"lang": lang, "platform": "instagram", "status": "PUBLISHED", "detail": f"reel_id={res['reel_id']}"})

    if not dry_run and results:
        append_publish_log(slug, results)
    return results


def main():
    ap = argparse.ArgumentParser(description="Trilingual official publisher for YouTube Shorts and Instagram Reels.")
    ap.add_argument("--auth-yt", choices=VALID_LANGS, help="Run one-time OAuth flow for YouTube channel (en|hi|te).")
    ap.add_argument("--publish", metavar="SLUG", help="Slug to publish (reads Exports/<slug>_<lang>.mp4).")
    ap.add_argument("--langs", default="en,hi,te", help="Comma-separated languages (default: en,hi,te).")
    ap.add_argument("--platforms", default="youtube,instagram", help="Comma-separated platforms (default: youtube,instagram).")
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), help="Override YouTube privacyStatus.")
    ap.add_argument("--dry-run", action="store_true", help="Validate files, metadata, routing, and payloads without uploading.")

    args = ap.parse_args()
    if args.auth_yt:
        auth_youtube(args.auth_yt)
        return 0
    if args.publish:
        langs = [x.strip() for x in args.langs.split(",") if x.strip()]
        plats = [x.strip() for x in args.platforms.split(",") if x.strip()]
        for l in langs:
            if l not in VALID_LANGS:
                raise ValueError(f"Invalid lang: {l}")
        for p in plats:
            if p not in VALID_PLATFORMS:
                raise ValueError(f"Invalid platform: {p}")
        publish(args.publish, langs, plats, args.privacy, args.dry_run)
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
