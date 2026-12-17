import json
from pathlib import Path

from pagerless.core.errors import ProviderError, RateLimited
from pagerless.core.result import Err, Ok
from pagerless.integrations.llm.mappers import GeminiMapper

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "gemini"
MAPPER = GeminiMapper("gemini", "configured-model")


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_recorded_success_maps_text_model_and_usage() -> None:
    result = MAPPER.to_completion(200, _fixture("success.json"))

    assert isinstance(result, Ok)
    assert json.loads(result.value.text)["status"] == "inconclusive"
    assert result.value.model == "gemini-3.5-flash-lite"
    assert result.value.usage.input_tokens == 25
    assert result.value.usage.output_tokens == 32


def test_success_skips_thoughts_and_counts_them_as_output() -> None:
    result = MAPPER.to_completion(200, _fixture("success.synthetic.json"))

    assert isinstance(result, Ok)
    assert json.loads(result.value.text)["confidence"] == 0.7
    assert result.value.model == "gemini-3.5-flash-lite"
    assert result.value.usage.input_tokens == 11520
    assert result.value.usage.output_tokens == 160
    assert result.value.usage.cost_micros == 0


def test_missing_model_version_falls_back_to_configured_model() -> None:
    body = json.loads(_fixture("success.synthetic.json"))
    del body["modelVersion"]

    result = MAPPER.to_completion(200, json.dumps(body).encode())

    assert isinstance(result, Ok)
    assert result.value.model == "configured-model"


def test_http_429_is_rate_limited() -> None:
    result = MAPPER.to_completion(429, b'{"error": {"message": "Quota exceeded, limit: 0"}}')

    assert isinstance(result, Err)
    assert isinstance(result.error, RateLimited)
    assert "limit: 0" in result.error.message


def test_other_http_errors_are_provider_errors() -> None:
    result = MAPPER.to_completion(400, b'{"error": {"message": "API key not valid"}}')

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert "http 400" in result.error.message


def test_blocked_prompt_is_provider_error() -> None:
    result = MAPPER.to_completion(200, _fixture("blocked.synthetic.json"))

    assert isinstance(result, Err)
    assert "SAFETY" in result.error.message


def test_cut_off_answer_is_provider_error() -> None:
    result = MAPPER.to_completion(200, _fixture("max_tokens.synthetic.json"))

    assert isinstance(result, Err)
    assert "MAX_TOKENS" in result.error.message


def test_garbage_body_is_provider_error() -> None:
    result = MAPPER.to_completion(200, b"<html>gateway error</html>")

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
