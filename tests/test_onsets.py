"""Unit tests for WP6 shared onset detector, ffprobe N/A nb_frames fallback, and idempotent burst curation."""

import json
from pathlib import Path
from types import SimpleNamespace

import analyze_all_frames
import curate_bursts
import numpy as np
from lib.onsets import detect_audio_onsets


def test_synthetic_click_track_onset_detection():
    sr = 48000
    dur_s = 6.0
    t = np.arange(int(sr * dur_s)) / sr
    y = np.zeros_like(t, dtype=np.float32)

    expected_s = [0.5, 1.5, 2.5, 3.5, 4.5]
    for ts in expected_s:
        idx0 = int(ts * sr)
        n = int(0.03 * sr)
        env = np.exp(-np.linspace(0, 6, n))
        # Broadband click + 3.5 kHz burst triggers both full flux and hf_flux
        y[idx0 : idx0 + n] += (0.8 * env * np.sin(2 * np.pi * 3500.0 * t[:n])).astype(np.float32)

    onsets_ms, strong_ms = detect_audio_onsets(y, sr=sr)
    assert len(onsets_ms) == len(expected_s)
    assert len(strong_ms) == len(expected_s)
    for exp_s, got_ms in zip(expected_s, onsets_ms):
        assert abs(got_ms - exp_s * 1000.0) <= 25.0


def test_get_video_timing_handles_na_nb_frames(monkeypatch, tmp_path: Path):
    dummy = tmp_path / "clip.mp4"
    dummy.write_bytes(b"mp4")

    class _FakeStream:
        width = 1080
        height = 1920
        average_rate = 30
        base_rate = 30
        guessed_rate = 30
        time_base = 1 / 30000
        duration = 60000
        frames = 0  # mimics missing nb_frames / "N/A"

    class _FakeContainer:
        streams = SimpleNamespace(video=[_FakeStream()])
        duration = None

        def decode(self, st):
            return [SimpleNamespace(pts=i * 1000, time_base=1 / 30000) for i in range(60)]

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    monkeypatch.setattr(analyze_all_frames.av, "open", lambda path: _FakeContainer())
    meta, pts_ms = analyze_all_frames.get_video_timing(dummy, expected_count=60)
    assert meta["nb_frames"] == 60
    assert len(pts_ms) == 60


def test_curate_bursts_creates_bak_and_is_idempotent(tmp_path: Path):
    tele = tmp_path / "telemetry.json"
    summ = tmp_path / "summary.json"
    sample = {
        "v1": {
            "meta": {"nb_frames": 120, "avg_fps": 30.0},
            "pts_ms": [round(i * 33.33, 2) for i in range(120)],
            "events": {
                "motion_bursts": [{"kind": "whip_pan", "peak_speed_px_per_frame_720p": 42.0, "peak_frame": 30}],
                "flash_frames": [{"delta_luma": 0.4, "frame": 60}],
                "impact_shakes": [],
                "object_reveals": [],
                "caption_events": [],
            },
        }
    }
    tele.write_text(json.dumps(sample), encoding="utf-8")

    curate_bursts.main(telemetry_path=tele, summary_path=summ)
    assert tele.with_suffix(".json.bak").exists()
    first = json.loads(tele.read_text(encoding="utf-8"))

    curate_bursts.main(telemetry_path=tele, summary_path=summ)
    second = json.loads(tele.read_text(encoding="utf-8"))
    assert first == second
    assert len(second["v1"]["top_10_burst_windows"]) == 2
