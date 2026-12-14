"""Golden determinism, JSON Schema validation, notebook integrity, and export audio verification tests."""

import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

WORKSPACE_DIR = Path(__file__).resolve().parent.parent / "Workspace"
ROOT = WORKSPACE_DIR.parent
if str(WORKSPACE_DIR / "mariana_bedroom") not in sys.path:
    sys.path.insert(0, str(WORKSPACE_DIR / "mariana_bedroom"))

import build_hf  # noqa: E402
import ffmpeg_master  # noqa: E402
from lib.schemas import validate_json  # noqa: E402


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_real_repo_json_files_pass_schemas():
    mb = WORKSPACE_DIR / "mariana_bedroom"
    ts = json.loads((mb / "voice" / "timing_summary.json").read_text(encoding="utf-8"))
    validate_json(ts, "timing_summary.schema.json", context="timing_summary")

    for lang in ("en", "hi", "te"):
        wd = json.loads((mb / "voice" / f"words_{lang}.json").read_text(encoding="utf-8"))
        validate_json(wd, "words.schema.json", context=f"words_{lang}")

        meta = json.loads((mb / f"metadata_{lang}.json").read_text(encoding="utf-8"))
        validate_json(meta, "metadata.schema.json", context=f"metadata_{lang}")

    ex_cfg = json.loads((WORKSPACE_DIR / "secrets" / "social_config.example.json").read_text(encoding="utf-8"))
    validate_json(ex_cfg, "social_config.schema.json", context="social_config.example")


def test_schema_validation_rejects_invalid_payload():
    with pytest.raises(ValueError, match="metadata.schema.json"):
        validate_json({"lang": "en", "title": "Bad"}, "metadata.schema.json", context="test")


def test_golden_hf_regenerates_byte_identical_across_all_three_languages(tmp_path: Path, monkeypatch):
    wp0 = json.loads((WORKSPACE_DIR / "_baseline" / "baseline_hashes.json").read_text(encoding="utf-8"))
    hardened = json.loads((WORKSPACE_DIR / "_baseline" / "hardened_hf_hashes.json").read_text(encoding="utf-8"))

    # Copy voice timing inputs into isolated temp workspace so repo working tree stays untouched
    tmp_mb = tmp_path / "mariana_bedroom"
    tmp_hf = tmp_mb / "hf"
    tmp_comp = tmp_hf / "compositions"
    shutil.copytree(WORKSPACE_DIR / "mariana_bedroom" / "voice", tmp_mb / "voice")

    monkeypatch.setattr(build_hf, "ROOT", tmp_mb)
    monkeypatch.setattr(build_hf, "HF_DIR", tmp_hf)
    monkeypatch.setattr(build_hf, "COMP_DIR", tmp_comp)
    monkeypatch.setattr(build_hf, "VOICE_DIR", tmp_mb / "voice")

    for lang in ("en", "hi", "te"):
        build_hf.build_lang(lang)
        cap_hash = _sha256(tmp_comp / "captions.html")
        idx_hash = _sha256(tmp_hf / "index.html")
        assert cap_hash == wp0["hf"][lang]["captions.html"], f"{lang} captions.html diverged from WP0 baseline"
        assert idx_hash == hardened[lang]["index.html"], f"{lang} index.html diverged from hardened golden hash"


def test_stored_audio_artifacts_match_wp0_hashes():
    wp0_audio = json.loads((WORKSPACE_DIR / "_baseline" / "baseline_hashes.json").read_text(encoding="utf-8"))["audio"]
    audio_dir = WORKSPACE_DIR / "mariana_bedroom" / "audio"
    for fname, expected_hash in wp0_audio.items():
        fpath = audio_dir / fname
        assert fpath.exists(), f"Missing stored audio artifact {fpath}"
        assert _sha256(fpath) == expected_hash


def test_colab_notebook_structure_and_guards():
    nb = json.loads((WORKSPACE_DIR / "colab_t4_gpu_worker.ipynb").read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    c2 = "".join(nb["cells"][2]["source"])
    c3 = "".join(nb["cells"][3]["source"])
    c4 = "".join(nb["cells"][4]["source"])
    assert "3a64efd1982465395abab4259b4091d5c8c56054c7267e9633e4f702a71ea3f4" in c2
    assert "PERC_LOSSLESS" in c3
    assert "CYCLES" in c3 and "OPTIX" in c3
    assert "scene_spec.json" in c3
    ast.parse(c3)
    assert "ffprobe" in c4


def test_local_exports_meet_broadcast_loudness_when_present():
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg unavailable")
    exports = [ROOT / "Exports" / f"mariana_bedroom_{lang}.mp4" for lang in ("en", "hi", "te")]
    if not all(p.exists() for p in exports):
        pytest.skip("Local Exports/*.mp4 are gitignored and absent in fresh clone")
    for mp4 in exports:
        metrics = ffmpeg_master.measure_media(mp4)
        ok, reason = ffmpeg_master.assert_broadcast_master(metrics)
        assert ok, f"{mp4.name}: {reason}"
