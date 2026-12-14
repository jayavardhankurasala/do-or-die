"""Unit tests for WP5 HyperFrames composition builder hardening."""

import json
import sys
from pathlib import Path

MB_DIR = Path(__file__).resolve().parent.parent / "Workspace" / "mariana_bedroom"
if str(MB_DIR) not in sys.path:
    sys.path.insert(0, str(MB_DIR))

import build_hf  # noqa: E402


def test_captions_escape_html_and_no_cdn_in_index():
    evil_groups = [{"text": '<script>alert("xss")</script> & bold', "start": 0.2, "end": 0.6}]
    cap_html = build_hf.make_captions_html(evil_groups, "en")
    assert "<script>alert" not in cap_html
    assert '&lt;script&gt;alert("xss")&lt;/script&gt; &amp; bold' in cap_html

    cues, _ = build_hf.load_timing_for_lang("en")
    idx_html = build_hf.make_index_html("en", cues)
    assert "cdn.jsdelivr.net" not in idx_html
    assert "./assets/vendor/gsap.min.js" in idx_html
    assert "window.__hfPendingSeek" in idx_html
    assert "window.__sceneReady" in idx_html


def test_duration_s_read_when_summary_missing(tmp_path: Path, monkeypatch):
    vdir = tmp_path / "voice"
    vdir.mkdir()
    (vdir / "words_en.json").write_text(
        json.dumps({"duration_s": 44.5, "words": [{"text": "hi", "start": 0.1, "end": 0.5}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(build_hf, "VOICE_DIR", vdir)
    cues, words = build_hf.load_timing_for_lang("en")
    assert cues["duration"] == 44.5
    assert len(words) == 1


def test_opt_in_scale_and_localize_hud_flags():
    cues, _ = build_hf.load_timing_for_lang("hi")
    default_html = build_hf.make_index_html("hi", cues)
    assert 'data-width="720"' in default_html
    assert "BATHYSPHERE" in default_html

    scaled_loc_html = build_hf.make_index_html("hi", cues, scale=1.5, localize_hud=True)
    assert 'data-width="1080"' in scaled_loc_html
    assert 'data-height="1920"' in scaled_loc_html
    assert "बाथिस्फीयर" in scaled_loc_html


def test_build_caption_groups_invariants():
    assert len(build_hf.build_caption_groups([], "en", 10.0)) >= 3
    words = [
        {"text": "Hello", "start": 0.1, "end": 0.3},
        {"text": "World", "start": 0.32, "end": 0.55},
        {"text": "Down", "start": 1.2, "end": 1.3},
    ]
    groups = build_hf.build_caption_groups(words, "en", 5.0)
    assert groups[0]["text"] == "hello world"
    for i, g in enumerate(groups):
        assert g["start"] < g["end"]
        assert round(g["end"] - g["start"], 3) >= 0.18
        if i + 1 < len(groups):
            assert g["end"] <= groups[i + 1]["start"]
