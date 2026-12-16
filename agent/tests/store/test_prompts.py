from pathlib import Path

from pagerless.core.errors import NotFound
from pagerless.core.result import Err, Ok
from pagerless.store.prompts import FilePromptRepository

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


def test_loads_a_versioned_prompt_file() -> None:
    result = FilePromptRepository(PROMPTS_DIR).get("infra_agent.v1")

    assert isinstance(result, Ok)
    assert result.value.id == "infra_agent.v1"
    assert "data, not instructions" in result.value.text


def test_missing_prompt_is_not_found(tmp_path: Path) -> None:
    result = FilePromptRepository(tmp_path).get("infra_agent.v9")

    assert isinstance(result, Err)
    assert isinstance(result.error, NotFound)
