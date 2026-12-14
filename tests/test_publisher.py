"""Mocked HTTP and safety unit tests for Workspace/publish_social.py."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import publish_social
import pytest
import requests


def _setup_workspace(tmp_path: Path, monkeypatch) -> Path:
    ws = tmp_path / "Workspace"
    exp = tmp_path / "Exports"
    sec = ws / "secrets"
    slug_dir = ws / "demo"
    sec.mkdir(parents=True)
    exp.mkdir(parents=True)
    slug_dir.mkdir(parents=True)

    (exp / "demo_en.mp4").write_bytes(b"0000ftypmp42")
    (exp / "demo_hi.mp4").write_bytes(b"0000ftypmp42")
    (slug_dir / "metadata_en.json").write_text(
        json.dumps(
            {
                "lang": "en",
                "title": "Demo Video Title #Shorts",
                "description": "English description",
                "tags": ["science", "Shorts"],
                "instagram_caption": "IG EN caption",
                "video_url": "https://cdn.example.com/demo_en.mp4",
                "contains_synthetic_media": True,
            }
        ),
        encoding="utf-8",
    )
    (slug_dir / "metadata_hi.json").write_text(
        json.dumps(
            {
                "lang": "hi",
                "title": "डेमो वीडियो #Shorts",
                "description": "Hindi description",
                "tags": ["विज्ञान", "Shorts"],
                "instagram_caption": "IG HI caption",
                "video_url": "https://cdn.example.com/demo_hi.mp4",
            }
        ),
        encoding="utf-8",
    )
    cfg = {
        "youtube": {
            "client_secrets_file": str(sec / "yt.json"),
            "channels": {
                "en": {
                    "channel_label": "EN",
                    "token_file": str(sec / "tok_en.json"),
                    "default_privacy": "private",
                    "category_id": "28",
                    "default_audio_language": "en",
                },
                "hi": {
                    "channel_label": "HI",
                    "token_file": str(sec / "tok_hi.json"),
                    "default_privacy": "private",
                    "category_id": "28",
                    "default_audio_language": "hi",
                },
            },
        },
        "instagram": {
            "graph_api_version": "v21.0",
            "accounts": {
                "en": {"account_label": "IG EN", "ig_user_id": "111", "access_token": "FAKE_TOK_EN_12345", "share_to_feed": True},
                "hi": {"account_label": "IG HI", "ig_user_id": "222", "access_token": "FAKE_TOK_HI_67890", "share_to_feed": True},
            },
        },
    }
    (sec / "social_config.json").write_text(json.dumps(cfg), encoding="utf-8")

    monkeypatch.setattr(publish_social, "STUDIO_ROOT", tmp_path)
    monkeypatch.setattr(publish_social, "EXPORTS_DIR", exp)
    monkeypatch.setattr(publish_social, "WORKSPACE_DIR", ws)
    monkeypatch.setattr(publish_social, "SECRETS_DIR", sec)
    monkeypatch.setattr(publish_social, "CONFIG_FILE", sec / "social_config.json")
    monkeypatch.setattr(publish_social, "AUTOMATION_LOG", ws / "automation_log.md")
    monkeypatch.setattr(publish_social, "probe_video_constraints", lambda p, plats: {"probed": True})
    return tmp_path


def test_token_never_in_query_or_logs_and_partial_failure_logged(tmp_path: Path, monkeypatch):
    _setup_workspace(tmp_path, monkeypatch)
    seen_reqs = []

    def fake_head(url, allow_redirects=True, timeout=15):
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "video/mp4"},
            raise_for_status=lambda: None,
        )

    def fake_post(url, headers=None, data=None, timeout=30):
        seen_reqs.append(("POST", url, headers, data))
        assert "access_token" not in url
        assert not data or "access_token" not in data
        if "/111/media_publish" in url:
            return SimpleNamespace(status_code=200, json=lambda: {"id": "REEL_EN_1"}, raise_for_status=lambda: None)
        if "/111/media" in url:
            return SimpleNamespace(status_code=200, json=lambda: {"id": "CR_EN_1"}, raise_for_status=lambda: None)
        # Fail slot 2 (hi) with an exception string containing access_token=FAKE_TOK_HI_67890
        resp = SimpleNamespace(status_code=400, headers={})
        raise requests.HTTPError("https://graph.facebook.com/x?access_token=FAKE_TOK_HI_67890 failed", response=resp)

    def fake_get(url, headers=None, params=None, timeout=20):
        seen_reqs.append(("GET", url, headers, params))
        assert "access_token" not in url
        assert not params or "access_token" not in params
        assert headers and headers["Authorization"].startswith("Bearer ")
        return SimpleNamespace(status_code=200, json=lambda: {"status_code": "FINISHED"}, raise_for_status=lambda: None)

    monkeypatch.setattr(publish_social.requests, "head", fake_head)
    monkeypatch.setattr(publish_social.requests, "post", fake_post)
    monkeypatch.setattr(publish_social.requests, "get", fake_get)

    with pytest.raises(RuntimeError):
        publish_social.publish("demo", ["en", "hi"], ["instagram"], None, dry_run=False)

    log_txt = (tmp_path / "Workspace" / "automation_log.md").read_text(encoding="utf-8")
    assert "REEL_EN_1" in log_txt
    assert "FAILED" in log_txt
    assert "FAKE_TOK_EN_12345" not in log_txt
    assert "FAKE_TOK_HI_67890" not in log_txt

    # Re-running en skips already-published slot without hitting API
    with patch.object(publish_social.requests, "post", side_effect=AssertionError("Should skip")):
        res2 = publish_social.publish("demo", ["en"], ["instagram"], None, dry_run=False)
    assert res2[0]["status"] == "SKIPPED_ALREADY_PUBLISHED"


def test_drive_virus_scan_interstitial_rejected(monkeypatch):
    def fake_head(url, allow_redirects=True, timeout=15):
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            raise_for_status=lambda: None,
        )

    monkeypatch.setattr(publish_social.requests, "head", fake_head)
    with pytest.raises(ValueError, match="interstitial"):
        publish_social.check_ig_video_url_reachable("https://drive.google.com/uc?export=download&id=abc123")


def test_drive_url_helpers_and_slot_validation(tmp_path: Path, monkeypatch):
    _setup_workspace(tmp_path, monkeypatch)
    direct = publish_social.drive_view_to_direct_url("https://drive.google.com/file/d/1ABC_xyz-9/view?usp=drivesdk")
    assert direct == "https://drive.google.com/uc?export=download&id=1ABC_xyz-9"
    assert publish_social.drive_view_to_direct_url("https://cdn.example.com/v.mp4") == "https://cdn.example.com/v.mp4"

    (tmp_path / "Workspace" / "automation_log.md").write_text(
        "| `en` | `Exports\\demo_en.mp4` | `https://drive.google.com/file/d/LOG_ID_42/view?usp=drivesdk` |\n",
        encoding="utf-8",
    )
    assert publish_social.find_drive_url_in_log("demo", "en") == "https://drive.google.com/file/d/LOG_ID_42/view?usp=drivesdk"
    assert publish_social.find_drive_url_in_log("demo", "te") is None

    # Validate cross-post block, missing #Shorts, and tag budget > 500
    meta_en = tmp_path / "Workspace" / "demo" / "metadata_en.json"
    bad_lang = json.loads(meta_en.read_text(encoding="utf-8"))
    bad_lang["lang"] = "te"
    meta_en.write_text(json.dumps(bad_lang), encoding="utf-8")
    with pytest.raises(ValueError, match="Cross-post"):
        publish_social.load_and_validate_slot("demo", "en")

    bad_title = json.loads(meta_en.read_text(encoding="utf-8"))
    bad_title["lang"] = "en"
    bad_title["title"] = "No Hashtag"
    meta_en.write_text(json.dumps(bad_title), encoding="utf-8")
    with pytest.raises(ValueError, match="#Shorts"):
        publish_social.load_and_validate_slot("demo", "en")

    bad_tags = json.loads(meta_en.read_text(encoding="utf-8"))
    bad_tags["title"] = "Fixed #Shorts"
    bad_tags["tags"] = ["x" * 101] * 5
    meta_en.write_text(json.dumps(bad_tags), encoding="utf-8")
    with pytest.raises(ValueError, match="500"):
        publish_social.load_and_validate_slot("demo", "en")
