"""Studio feature flags and language gating (1-line re-enable for hi/te once audio QA passes)."""

import os

ALL_LANGS: tuple[str, ...] = ("en", "hi", "te")

# Temporarily gate hi & te by default until WP14 audio pacing passes listening QA.
# To re-enable all 3 languages by default, change this 1 line to: ["en", "hi", "te"]
ENABLED_LANGS: list[str] = ["en"]

LANGUAGE_DISPLAY = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
}


def get_enabled_langs() -> list[str]:
    """Return enabled language codes from DOORDIE_ENABLED_LANGS env or ENABLED_LANGS."""
    override = os.environ.get("DOORDIE_ENABLED_LANGS", "").strip()
    if override:
        langs = [x.strip() for x in override.split(",") if x.strip()]
        for lang in langs:
            if lang not in ALL_LANGS:
                raise ValueError(f"Unsupported language in DOORDIE_ENABLED_LANGS: {lang!r}")
        if langs:
            return langs
    return list(ENABLED_LANGS)


def resolve_target_langs(langs_arg: str | list[str] | None = None, all_langs: bool = False) -> list[str]:
    """Resolve CLI/UI language selection supporting --all-langs, explicit --langs, or ENABLED_LANGS default."""
    if all_langs:
        return list(ALL_LANGS)
    if langs_arg is None:
        return get_enabled_langs()
    if isinstance(langs_arg, str):
        parsed = [x.strip() for x in langs_arg.split(",") if x.strip()]
    else:
        parsed = [str(x).strip() for x in langs_arg if str(x).strip()]
    if not parsed:
        return get_enabled_langs()
    for lang in parsed:
        if lang not in ALL_LANGS:
            raise ValueError(f"Unsupported language {lang!r}; expected subset of {ALL_LANGS}")
    return parsed


def language_ui_options() -> list[dict]:
    """Return UI language cards preserving hi/te behind Beta / Upgrading badges when disabled."""
    enabled = set(get_enabled_langs())
    return [
        {
            "code": code,
            "label": LANGUAGE_DISPLAY[code],
            "enabled": code in enabled,
            "badge": "Active" if code in enabled else "Beta / Upgrading",
        }
        for code in ALL_LANGS
    ]
