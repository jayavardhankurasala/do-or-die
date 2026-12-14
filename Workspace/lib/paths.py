"""Portable workspace path & headless browser discovery anchored on DOORDIE_ROOT."""

import os
import shutil
from pathlib import Path

_WIN_DEFAULT = Path(r"E:\doordie")


def get_doordie_root() -> Path:
    """Resolve repository root via DOORDIE_ROOT env var, E:\\doordie on Windows, or repo layout fallback."""
    override = os.environ.get("DOORDIE_ROOT", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    if os.name == "nt" and _WIN_DEFAULT.exists():
        return _WIN_DEFAULT
    return Path(__file__).resolve().parent.parent.parent


DOORDIE_ROOT = get_doordie_root()
WORKSPACE_DIR = DOORDIE_ROOT / "Workspace"
INPUTS_DIR = DOORDIE_ROOT / "Inputs"
EXPORTS_DIR = DOORDIE_ROOT / "Exports"
REFERENCES_DIR = DOORDIE_ROOT / "References"
TMP_DIR = DOORDIE_ROOT / "remotion-tmp"
SHARED_VENDOR_DIR = WORKSPACE_DIR / "_shared" / "vendor"
FONTS_DIR = WORKSPACE_DIR / "fonts"
AUTOMATION_LOG = WORKSPACE_DIR / "automation_log.md"


def configure_temp_env(env: dict[str, str] | None = None, set_whisper_home: bool = False) -> dict[str, str]:
    """Ensure TEMP/TMP/REMOTION_TMP stay inside DOORDIE_ROOT/remotion-tmp instead of C:\\."""
    target = env if env is not None else os.environ
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    tmp_posix = TMP_DIR.as_posix()
    target["TEMP"] = tmp_posix
    target["TMP"] = tmp_posix
    target["REMOTION_TMP"] = tmp_posix
    target.setdefault("EARSHOT_THREADS", "3")
    if set_whisper_home:
        target.setdefault("HF_HOME", str(WORKSPACE_DIR / "whisper-cache"))
        target.setdefault("HF_HUB_DISABLE_XET", "1")
    return target


def find_headless_chrome() -> Path:
    """Resolve headless Chromium / chrome-headless-shell cross-platform without personal paths."""
    env_exe = os.environ.get("CHROME_EXE", "").strip()
    if env_exe and Path(env_exe).exists():
        return Path(env_exe)

    for candidate in ("chrome-headless-shell", "google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(candidate)
        if found:
            return Path(found)

    cache_roots = [
        Path.home() / ".cache" / "hyperframes" / "chrome",
        Path.home() / "AppData" / "Local" / "ms-playwright",
    ]
    exe_names = ("chrome-headless-shell.exe", "chrome.exe") if os.name == "nt" else ("chrome-headless-shell", "chrome")
    for root in cache_roots:
        if root.exists():
            for exe_name in exe_names:
                matches = sorted(root.rglob(exe_name), reverse=True)
                if matches:
                    return matches[0]

    raise FileNotFoundError(
        "Headless Chrome not found. Set CHROME_EXE or run `npx hyperframes browser ensure`."
    )
