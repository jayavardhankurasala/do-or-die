"""Shared deterministic JavaScript snippet and resolution/aspect helpers for Three.js procedural scenes."""

from __future__ import annotations

ASPECT_RESOLUTIONS: dict[tuple[str, str], tuple[int, int]] = {
    ("720p", "9:16"): (720, 1280),
    ("1080p", "9:16"): (1080, 1920),
    ("720p", "16:9"): (1280, 720),
    ("1080p", "16:9"): (1920, 1080),
}


def resolve_dimensions(
    resolution: str = "720p",
    aspect: str = "9:16",
    scale: float | None = None,
) -> tuple[int, int]:
    """Resolve canvas pixel dimensions `(width, height)` for `--resolution`, `--aspect`, and legacy `--scale`.

    Preserves WP5 legacy `--scale` behavior when using default `720p` + `9:16` with `scale != 1.0`.
    """
    key = (resolution, aspect)
    if key not in ASPECT_RESOLUTIONS:
        raise ValueError(f"Unsupported resolution/aspect combination: {resolution!r} / {aspect!r}")
    base_w, base_h = ASPECT_RESOLUTIONS[key]
    if scale is not None and abs(scale - 1.0) > 1e-6 and key == ("720p", "9:16"):
        return int(round(base_w * scale)), int(round(base_h * scale))
    return base_w, base_h


def js_seeded_fn(indent: int = 6) -> str:
    """Return a deterministic seeded(i) JS helper formatted cleanly for HTML templates."""
    pad = " " * indent
    return (
        f"{pad}function seeded(i) {{\n"
        f"{pad}  const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;\n"
        f"{pad}  return x - Math.floor(x);\n"
        f"{pad}}}"
    )
