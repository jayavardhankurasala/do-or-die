"""JSON Schema validation helper for DoOrDie configs, metadata, and timing artifacts."""

import json

import jsonschema

from lib.paths import WORKSPACE_DIR

SCHEMAS_DIR = WORKSPACE_DIR / "schemas"
_SCHEMA_CACHE: dict[str, dict] = {}


def load_schema(name: str) -> dict:
    """Load and cache JSON schema by filename (e.g. 'words.schema.json')."""
    if name not in _SCHEMA_CACHE:
        path = SCHEMAS_DIR / name
        _SCHEMA_CACHE[name] = json.loads(path.read_text(encoding="utf-8"))
    return _SCHEMA_CACHE[name]


def validate_json(data: dict, schema_name: str, context: str = "") -> None:
    """Validate data against Workspace/schemas/<schema_name>, raising ValueError with clear context on failure."""
    schema = load_schema(schema_name)
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as exc:
        loc = ".".join(str(p) for p in exc.absolute_path) or "<root>"
        prefix = f"[{context}] " if context else ""
        raise ValueError(f"{prefix}Schema '{schema_name}' validation failed at {loc}: {exc.message}") from exc
