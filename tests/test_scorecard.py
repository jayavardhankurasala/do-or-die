"""Unit tests for WP11 closed-loop @verifier scorecard classification, strict mode, and cleanup."""

from pathlib import Path

import pytest
import scorecard


def test_evaluate_scorecard_pass_warn_fail_and_cleanup(tmp_path: Path, monkeypatch):
    tele = {
        "meta": {"width": 1080, "height": 1920, "avg_fps": 30.0, "duration_s": 48.7},
        "motion_summary": {"whip_pans_count": 4, "hold_frames_pct": 18.5},
        "caption_summary": {"hold_per_word_median_ms": 250.0, "bounce_settle_median_frames": 2.0},
        "visual_summary": {"caption_band_from_bottom_pct": 31.5, "ink_pixel_share_pct": 3.4},
        "audio_summary": {"onset_per_s": 1.4, "strong_sfx_per_s": 0.65},
    }
    loud_ok = {"integrated_lufs": -14.2, "true_peak_dbtp": -1.2, "lra_lu": 2.6}
    card = scorecard.evaluate_scorecard(tele, loud_ok)
    assert card["overall"] == "pass"
    assert card["counts"]["fail"] == 0

    # Loudness out of spec triggers fail
    loud_bad = {"integrated_lufs": -18.0, "true_peak_dbtp": 0.2, "lra_lu": 12.0}
    card_bad = scorecard.evaluate_scorecard(tele, loud_bad)
    assert card_bad["overall"] == "fail"
    assert card_bad["counts"]["fail"] == 3

    # Test strict exit and try/finally cleanup when ffmpeg fails mid-extract
    exp_dir = tmp_path / "Exports"
    tmp_dir = tmp_path / "remotion-tmp"
    exp_dir.mkdir()
    (exp_dir / "bad_en.mp4").write_bytes(b"mp4")
    monkeypatch.setattr(scorecard, "EXPORTS_DIR", exp_dir)
    monkeypatch.setattr(scorecard, "TMP_DIR", tmp_dir)

    def _fail_run(*a, **k):
        return type("R", (), {"returncode": 1, "stderr": "boom"})()

    monkeypatch.setattr(scorecard.subprocess, "run", _fail_run)
    with pytest.raises(RuntimeError):
        scorecard.score_export("bad", "en")
    assert not (tmp_dir / "scorecard_bad_en").exists()
