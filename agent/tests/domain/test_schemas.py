import json
from pathlib import Path

from pagerless.domain.schemas import json_schemas

SCHEMAS_DIR = Path(__file__).resolve().parents[3] / "schemas"
FIX = "schemas/ drifted from the models: run `uv run python scripts/generate_schemas.py`"


def test_schemas_dir_matches_models() -> None:
    expected = json_schemas()

    assert {p.name for p in SCHEMAS_DIR.glob("*.json")} == set(expected), FIX
    for name, schema in expected.items():
        on_disk = json.loads((SCHEMAS_DIR / name).read_text(encoding="utf-8"))
        assert on_disk == schema, f"{name}: {FIX}"
