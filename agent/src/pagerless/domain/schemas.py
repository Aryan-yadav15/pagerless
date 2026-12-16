"""The public contracts exported to `schemas/*.json` (CLAUDE.md §5).

Pure: builds the schema dicts. `scripts/generate_schemas.py` writes them; a test catches drift.
"""

from collections.abc import Mapping

from pagerless.domain.alert import Alert
from pagerless.domain.base import DomainModel
from pagerless.domain.evidence import EvidenceBundle
from pagerless.domain.findings import Brief, Finding
from pagerless.domain.investigation import Investigation
from pagerless.domain.scenario import Scenario

PUBLIC_MODELS: tuple[type[DomainModel], ...] = (
    Alert,
    EvidenceBundle,
    Finding,
    Brief,
    Investigation,
    Scenario,
)


def json_schemas() -> Mapping[str, dict[str, object]]:
    """File name → JSON Schema, e.g. `evidence_bundle.json`."""
    return {f"{_snake(m.__name__)}.json": m.model_json_schema() for m in PUBLIC_MODELS}


def _snake(name: str) -> str:
    return "".join(f"_{c.lower()}" if c.isupper() and i else c.lower() for i, c in enumerate(name))
