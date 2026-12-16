import json
from pathlib import Path

from pagerless.core.errors import ProviderError, RateLimited
from pagerless.core.result import Err, Ok
from pagerless.integrations.llm.mappers import ClaudeCodeMapper

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "claude_code"
MAPPER = ClaudeCodeMapper("claude_code")


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_success_maps_structured_output_model_and_usage() -> None:
    result = MAPPER.to_completion(_fixture("success.json"))

    assert isinstance(result, Ok)
    assert json.loads(result.value.text)["confidence"] == 0.7
    assert result.value.model == "claude-opus-5-5"
    assert result.value.usage.input_tokens == 1136
    assert result.value.usage.output_tokens == 338
    assert result.value.usage.cost_micros == 15840


def test_falls_back_to_result_text_without_structured_output() -> None:
    envelope = json.loads(_fixture("success.json"))
    del envelope["structured_output"]

    result = MAPPER.to_completion(json.dumps(envelope).encode())

    assert isinstance(result, Ok)
    assert result.value.text == envelope["result"]


def test_usage_limit_is_rate_limited() -> None:
    result = MAPPER.to_completion(_fixture("rate_limited.synthetic.json"))

    assert isinstance(result, Err)
    assert isinstance(result.error, RateLimited)


def test_error_envelope_is_provider_error() -> None:
    result = MAPPER.to_completion(_fixture("error.synthetic.json"))

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert "error_during_execution" in result.error.message


def test_garbage_output_is_provider_error() -> None:
    result = MAPPER.to_completion(b"Welcome to Claude Code! Please log in.")

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
