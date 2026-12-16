"""Regenerate `schemas/*.json` from the agent's Pydantic models. Never hand-edit those files.

Usage: uv run python scripts/generate_schemas.py
"""

import json
from pathlib import Path

from pagerless.domain.schemas import json_schemas

SCHEMAS_DIR = Path(__file__).resolve().parent.parent / "schemas"


def render(schema: dict[str, object]) -> str:
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"


def main() -> None:
    SCHEMAS_DIR.mkdir(exist_ok=True)
    expected = json_schemas()
    for stale in SCHEMAS_DIR.glob("*.json"):
        if stale.name not in expected:
            stale.unlink()
    for name, schema in expected.items():
        (SCHEMAS_DIR / name).write_text(render(schema), encoding="utf-8")


if __name__ == "__main__":
    main()
