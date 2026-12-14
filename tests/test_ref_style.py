"""Unit tests locking all generated videos to the calibrated video1..5 reference style."""

import statistics
import sys
from pathlib import Path

WORKSPACE_DIR = Path(__file__).resolve().parent.parent / "Workspace"
if str(WORKSPACE_DIR) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR))

from lib.captions import build_caption_groups  # noqa: E402
from lib.ref_style import STYLE_A_SPEC, validate_composition_against_ref_style  # noqa: E402
from lib.scene_templates import build_styled_generic_project  # noqa: E402


def test_generated_ui_project_enforces_video1_to_5_style_lock(tmp_path: Path):
    words = [
        {"text": w, "start": round(0.1 + i * 0.24, 3), "end": round(0.32 + i * 0.24, 3)}
        for i, w in enumerate(["put", "your", "house", "inside", "a", "giant", "storm", "bubble"])
    ]
    idx_path, cap_path = build_styled_generic_project(
        tmp_path / "hf",
        lang="en",
        hook_title="TEST STORM",
        words=words,
        duration_s=3.2,
        resolution="720p",
        aspect="9:16",
    )
    idx_html = idx_path.read_text(encoding="utf-8")
    cap_html = cap_path.read_text(encoding="utf-8")

    ok, errors = validate_composition_against_ref_style(idx_html, cap_html, style="A")
    assert ok, errors
    assert "EdgesGeometry" in idx_html
    assert "makeToonHuman" in idx_html or "RoundedBoxGeometry" in idx_html
    assert "stylea-title-txt" in idx_html
    assert "bottom: 31.5%;" in cap_html


def test_reference_tight_caption_cadence_matches_video1_to_4_target():
    words = [
        {"text": w, "start": round(0.2 + i * 0.25, 3), "end": round(0.42 + i * 0.25, 3)}
        for i, w in enumerate(
            "put your bedroom on venus and it cooks before you can unpack".split()
        )
    ]
    groups = build_caption_groups(words, "en", 4.0, cadence_mode="reference_tight")
    holds_ms = [(g["end"] - g["start"]) * 1000.0 for g in groups]
    med_ms = statistics.median(holds_ms)
    lo, hi = STYLE_A_SPEC["caption_hold_target_ms"]
    assert lo - 35 <= med_ms <= hi + 55
    assert all(g["text"] == g["text"].lower() for g in groups)
