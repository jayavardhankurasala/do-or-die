"""Shared deterministic JavaScript snippet helpers for Three.js procedural scenes."""


def js_seeded_fn(indent: int = 6) -> str:
    """Return a deterministic seeded(i) JS helper formatted cleanly for HTML templates."""
    pad = " " * indent
    return (
        f"{pad}function seeded(i) {{\n"
        f"{pad}  const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;\n"
        f"{pad}  return x - Math.floor(x);\n"
        f"{pad}}}"
    )
