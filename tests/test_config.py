"""Unit tests for WP13 language gating feature flags."""

import lib.config as config


def test_enabled_langs_default_and_overrides(monkeypatch):
    monkeypatch.delenv("DOORDIE_ENABLED_LANGS", raising=False)
    assert config.ENABLED_LANGS == ["en"]
    assert config.get_enabled_langs() == ["en"]
    assert config.resolve_target_langs() == ["en"]
    assert config.resolve_target_langs("en,hi,te") == ["en", "hi", "te"]
    assert config.resolve_target_langs(all_langs=True) == ["en", "hi", "te"]

    monkeypatch.setenv("DOORDIE_ENABLED_LANGS", "en,te")
    assert config.resolve_target_langs() == ["en", "te"]

    monkeypatch.delenv("DOORDIE_ENABLED_LANGS", raising=False)
    ui_opts = {x["code"]: x for x in config.language_ui_options()}
    assert ui_opts["en"]["enabled"] is True
    assert ui_opts["hi"]["enabled"] is False
    assert ui_opts["te"]["enabled"] is False
    assert "Beta" in ui_opts["hi"]["badge"]
    assert "Beta" in ui_opts["te"]["badge"]
