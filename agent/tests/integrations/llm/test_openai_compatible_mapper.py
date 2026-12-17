import json
from pathlib import Path

from pagerless.core.errors import ProviderError, RateLimited
from pagerless.core.result import Err, Ok
from pagerless.integrations.llm.mappers import OpenAiCompatibleMapper

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "openai_compatible"
MAPPER = OpenAiCompatibleMapper("openai_compatible", "configured/model")


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _body(**changes: object) -> bytes:
    body = json.loads(_fixture("success.synthetic.json"))
    body.update(changes)
    return json.dumps(body).encode()


def test_recorded_aicredits_response_maps_text_model_and_usage() -> None:
    result = MAPPER.to_completion(200, _fixture("success.json"))

    assert isinstance(result, Ok)
    assert json.loads(result.value.text)["status"] == "suspected"
    assert result.value.model == "claude-haiku-5-5"
    assert result.value.usage.input_tokens == 132
    assert result.value.usage.output_tokens == 188


def test_success_maps_text_model_and_usage_ignoring_router_extras() -> None:
    result = MAPPER.to_completion(200, _fixture("success.synthetic.json"))

    assert isinstance(result, Ok)
    assert json.loads(result.value.text)["confidence"] == 0.7
    assert result.value.model == "anthropic/claude-haiku-5.5"
    assert result.value.usage.input_tokens == 11520
    # completion_tokens already includes the 40 reasoning tokens.
    assert result.value.usage.output_tokens == 160
    # usage.cost is INR; LlmUsage has no currency yet, so it isn't mixed into cost_micros.
    assert result.value.usage.cost_micros == 0


def test_reports_the_model_that_answered_not_the_configured_one() -> None:
    result = MAPPER.to_completion(200, _body(model="google/gemini-3.8-flash"))

    assert isinstance(result, Ok)
    assert result.value.model == "google/gemini-3.8-flash"


def test_missing_model_falls_back_to_configured_model() -> None:
    body = json.loads(_fixture("success.synthetic.json"))
    del body["model"]

    result = MAPPER.to_completion(200, json.dumps(body).encode())

    assert isinstance(result, Ok)
    assert result.value.model == "configured/model"


def test_cut_off_answer_is_provider_error() -> None:
    result = MAPPER.to_completion(200, _fixture("length.synthetic.json"))

    assert isinstance(result, Err)
    assert "finish reason length" in result.error.message


def test_no_choices_is_provider_error() -> None:
    result = MAPPER.to_completion(200, _body(choices=[]))

    assert isinstance(result, Err)
    assert "no choices" in result.error.message


def test_null_content_is_provider_error() -> None:
    choice = {
        "index": 0,
        "message": {"role": "assistant", "content": None},
        "finish_reason": "stop",
    }

    result = MAPPER.to_completion(200, _body(choices=[choice]))

    assert isinstance(result, Err)
    assert "empty result" in result.error.message


def test_error_inside_a_200_body_is_provider_error() -> None:
    body = b'{"error": {"message": "upstream failed", "type": "upstream_error", "code": 502}}'

    result = MAPPER.to_completion(200, body)

    assert isinstance(result, Err)
    assert "upstream failed" in result.error.message


def test_http_429_is_rate_limited() -> None:
    body = b'{"error": {"message": "Concurrency Limit Exceeded", "type": "rate_limit_error"}}'

    result = MAPPER.to_completion(429, body)

    assert isinstance(result, Err)
    assert isinstance(result.error, RateLimited)
    assert "Concurrency Limit Exceeded" in result.error.message


def test_http_402_names_the_empty_wallet() -> None:
    body = b'{"error": {"message": "Insufficient balance", "type": "insufficient_quota"}}'

    result = MAPPER.to_completion(402, body)

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert "http 402" in result.error.message
    assert "insufficient_quota" in result.error.message


def test_garbage_body_is_provider_error() -> None:
    result = MAPPER.to_completion(200, b"<html>bad gateway</html>")

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
