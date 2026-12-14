"""Unit tests for WP15 multi-resolution & 9:16 vs 16:9 aspect ratio adaptation."""

import sys
from pathlib import Path

import pytest

WORKSPACE_DIR = Path(__file__).resolve().parent.parent / "Workspace"
MB_DIR = WORKSPACE_DIR / "mariana_bedroom"
for p in (WORKSPACE_DIR, MB_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import build_hf  # noqa: E402
from lib.scene_js import resolve_dimensions  # noqa: E402


def test_resolve_dimensions_all_presets_and_legacy_scale():
    assert resolve_dimensions("720p", "9:16") == (720, 1280)
    assert resolve_dimensions("1080p", "9:16") == (1080, 1920)
    assert resolve_dimensions("720p", "16:9") == (1280, 720)
    assert resolve_dimensions("1080p", "16:9") == (1920, 1080)
    assert resolve_dimensions("720p", "9:16", scale=1.5) == (1080, 1920)
    with pytest.raises(ValueError):
        resolve_dimensions("4k", "9:16")


def test_landscape_16_9_html_adapts_camera_aspect_and_captions():
    cues = dict(build_hf.DEFAULT_TIMING)
    cues["beat3_bolt"] = 14.0
    cues["beat4_power_end"] = 22.0
    html_720 = build_hf.make_index_html("en", cues, resolution="720p", aspect="16:9")
    assert 'data-width="1280"' in html_720
    assert 'data-height="720"' in html_720
    assert "PerspectiveCamera(34, 1280 / 720, 0.2, 120)" in html_720

    html_1080 = build_hf.make_index_html("en", cues, resolution="1080p", aspect="16:9")
    assert 'data-width="1920"' in html_1080
    assert 'data-height="1080"' in html_1080
    assert "transform: scale(1.5)" in html_1080

    caps = build_hf.make_captions_html(
        [{"start": 0.2, "end": 0.6, "text": "TEST CAPTION"}],
        "en",
        aspect="16:9",
    )
    assert "bottom: 14%;" in caps
    assert 'data-width="1280" data-height="720"' in caps
