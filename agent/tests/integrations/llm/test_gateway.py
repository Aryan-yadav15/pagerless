from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import BaseModel

from pagerless.core.clock import ManualClock, SystemClock
from pagerless.core.config import LlmSettings
from pagerless.core.errors import (
    AllProvidersFailed,
    AppError,
    ProviderError,
    SchemaViolation,
    Timeout,
)
from pagerless.core.result import Err, Ok
from pagerless.domain.llm import LlmRequest
from pagerless.integrations.llm.gateway import LlmGateway
from pagerless.integrations.llm.providers.fake import FakeLlmProvider

T0 = datetime(2026, 12, 16, tzinfo=UTC)
VERSION = "test_agent.v1"
VALID = '{"cause": "redis down", "confidence": 0.9}'
INVALID = '{"cause": "redis down"}'
REQUEST = LlmRequest(prompt_version=VERSION, system="You are an SRE.", prompt="<evidence/>")


class Answer(BaseModel):
    cause: str
    confidence: float


def _fake(answers: Sequence[str | AppError], name: str = "fake") -> FakeLlmProvider:
    return FakeLlmProvider({VERSION: answers}, clock=ManualClock(T0), name=name)


def _gateway(*providers: FakeLlmProvider, **settings: float) -> LlmGateway:
    return LlmGateway(providers, LlmSettings.model_validate(settings), ManualClock(T0))


async def test_valid_answer_is_returned_typed() -> None:
    result = await _gateway(_fake([VALID])).generate(REQUEST, Answer)

    assert isinstance(result, Ok)
    assert result.value == Answer(cause="redis down", confidence=0.9)
    assert result.meta["provider"] == "fake"
    assert result.meta["attempts"] == "1"


async def test_prompt_carries_response_schema() -> None:
    provider = _fake([VALID])

    await _gateway(provider).generate(REQUEST, Answer)

    assert "<response_schema>" in provider.calls[0].prompt
    assert provider.calls[0].response_schema == Answer.model_json_schema()


async def test_json_inside_fences_is_accepted() -> None:
    result = await _gateway(_fake([f"Here you go:\n```json\n{VALID}\n```"])).generate(
        REQUEST, Answer
    )

    assert isinstance(result, Ok)


async def test_invalid_then_valid_retries_once_with_the_error() -> None:
    provider = _fake([INVALID, VALID])

    result = await _gateway(provider).generate(REQUEST, Answer)

    assert isinstance(result, Ok)
    assert result.meta["attempts"] == "2"
    assert "confidence" in provider.calls[1].prompt.split("<validation_errors>")[1]


async def test_invalid_twice_is_schema_violation_without_fallback() -> None:
    backup = _fake([VALID], name="backup")

    result = await _gateway(_fake([INVALID]), backup).generate(REQUEST, Answer)

    assert isinstance(result, Err)
    assert isinstance(result.error, SchemaViolation)
    assert backup.calls == []


async def test_provider_error_falls_back_to_next_provider() -> None:
    failing = _fake([ProviderError(message="boom", provider="fake")])

    result = await _gateway(failing, _fake([VALID], name="backup")).generate(REQUEST, Answer)

    assert isinstance(result, Ok)
    assert result.meta["provider"] == "backup"


async def test_all_failing_returns_every_cause() -> None:
    first = _fake([ProviderError(message="a", provider="fake")])
    second = _fake([ProviderError(message="b", provider="backup")], name="backup")

    result = await _gateway(first, second).generate(REQUEST, Answer)

    assert isinstance(result, Err)
    assert isinstance(result.error, AllProvidersFailed)
    assert [c.message for c in result.error.causes] == ["a", "b"]


async def test_slow_provider_times_out_and_falls_back() -> None:
    slow = FakeLlmProvider({VERSION: [VALID]}, clock=SystemClock(), delay_s=5, name="slow")
    gateway = _gateway(slow, _fake([VALID], name="backup"), timeout_s=0.01)

    result = await gateway.generate(REQUEST, Answer)

    assert isinstance(result, Ok)
    assert result.meta["provider"] == "backup"


async def test_timeout_is_a_typed_cause() -> None:
    slow = FakeLlmProvider({VERSION: [VALID]}, clock=SystemClock(), delay_s=5)

    result = await _gateway(slow, timeout_s=0.01).generate(REQUEST, Answer)

    assert isinstance(result, Err)
    assert isinstance(result.error, AllProvidersFailed)
    assert isinstance(result.error.causes[0], Timeout)


async def test_open_breaker_skips_provider() -> None:
    failing = _fake([ProviderError(message="boom", provider="fake")])
    gateway = _gateway(failing, breaker_failures=1)
    await gateway.generate(REQUEST, Answer)

    result = await gateway.generate(REQUEST, Answer)

    assert len(failing.calls) == 1
    assert isinstance(result, Err)
    assert isinstance(result.error, AllProvidersFailed)
    assert result.error.causes[0].message == "circuit open"


async def test_unknown_prompt_version_is_a_provider_error() -> None:
    request = REQUEST.model_copy(update={"prompt_version": "other.v1"})

    result = await _gateway(_fake([VALID])).generate(request, Answer)

    assert isinstance(result, Err)
    assert isinstance(result.error, AllProvidersFailed)
