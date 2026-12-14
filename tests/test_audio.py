"""Unit tests for WP3 audio mastering, ebur128 parsing, and stop_down click-free fading."""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import ffmpeg_master
import numpy as np
import pytest

AUDIO_DIR = Path(__file__).resolve().parent.parent / "Workspace" / "mariana_bedroom" / "audio"
if str(AUDIO_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIO_DIR))

import build_audio  # noqa: E402


def test_parse_ebur128_handles_normal_and_inf():
    normal = "Summary:\n  Integrated loudness:\n    I:         -14.2 LUFS\n  Loudness range:\n    LRA:         2.5 LU\n  True peak:\n    Peak:       -1.2 dBFS\n"
    m = ffmpeg_master.parse_ebur128_output(normal, "mix.wav")
    assert m["integrated_lufs"] == -14.2
    assert m["true_peak_dbtp"] == -1.2
    assert m["lra_lu"] == 2.5
    ok, _ = ffmpeg_master.assert_broadcast_master(m)
    assert ok

    silent = "Summary:\n  Integrated loudness:\n    I:         -inf LUFS\n  Loudness range:\n    LRA:         0.0 LU\n  True peak:\n    Peak:       -inf dBFS\n"
    ms = ffmpeg_master.parse_ebur128_output(silent, "silent.wav")
    assert ms["integrated_lufs"] == float("-inf")
    assert math.isinf(ms["true_peak_dbtp"])
    ok_s, _ = ffmpeg_master.assert_broadcast_master(ms)
    assert not ok_s


def test_dynamic_normalization_warns_or_raises(tmp_path: Path, monkeypatch):
    import lib.audio_utils as audio_utils

    wav = tmp_path / "in.wav"
    out = tmp_path / "out.wav"
    wav.write_bytes(b"RIFF")

    monkeypatch.setattr(audio_utils.subprocess, "check_output", lambda *a, **k: "10.0")
    p1 = SimpleNamespace(
        stderr='{"input_i":"-20.0","input_tp":"0.1","input_lra":"4.0","input_thresh":"-30.0","target_offset":"0.1"}'
    )
    p2 = SimpleNamespace(
        stderr='{"output_i":"-14.2","output_tp":"-1.6","normalization_type":"dynamic","input_i":"-20.0","input_tp":"0.1"}'
    )
    calls = [p1, p2]
    monkeypatch.setattr(audio_utils, "run_ffmpeg", lambda args: calls.pop(0))

    with pytest.warns(RuntimeWarning, match="dynamic"):
        res = ffmpeg_master.master_two_pass(wav, out)
    assert res["normalization_type"] == "dynamic"

    calls.extend([p1, p2])
    with pytest.raises(RuntimeError, match="dynamic"):
        ffmpeg_master.master_two_pass(wav, out, strict_linear=True)


def test_add_at_stop_down_has_no_click_discontinuity():
    bus = np.zeros((48000, 2), dtype=np.float64)
    clip = np.ones((24000, 2), dtype=np.float64) * 0.5
    build_audio.add_at(bus, clip, 0.10, gain_db=0.0, stop_window=(0.25, 0.45))

    max_diff = float(np.max(np.abs(np.diff(bus, axis=0))))
    assert max_diff < 0.02, f"Expected smooth 5ms stop_down edge fade, got step jump {max_diff}"
    # Inside core of stop_down window should still be muted
    mid_start = int(0.28 * 48000)
    mid_end = int(0.42 * 48000)
    assert float(np.max(np.abs(bus[mid_start:mid_end]))) == 0.0
