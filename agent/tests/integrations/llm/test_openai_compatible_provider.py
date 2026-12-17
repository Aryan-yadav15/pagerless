"""Runs the real HTTP path against `httpx2.MockTransport`: no network, no model."""

import json
from pathlib import Path

import httpx2

from pagerless.core.config import OpenAiCompatibleSettings
from pagerless.core.errors import ProviderError
from pagerless.core.result import Err, Ok
from pagerless.integrations.llm.base import LlmCall
from pagerless.integrations.llm.providers.openai_compatible import OpenAiCompatibleLlmProvider

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "openai_compatible"
KEY = "sk-live-test123"
SETTINGS = OpenAiCompatibleSettings(
    base_url="https://router.test/v1", model="anthropic/claude-haiku-5.5", max_output_tokens=4096
)
CALL = LlmCall(
    prompt_version="test_agent.v1",
    system="You are an SRE.",
    prompt="<evidence>redis refused</evidence>",
    response_schema={"type": "object"},
)


def _provider(transport: httpx2.MockTransport) -> OpenAiCompatibleLlmProvider:
    return OpenAiCompatibleLlmProvider(SETTINGS, KEY, transport=transport)


def _ok() -> httpx2.Response:
    return httpx2.Response(200, content=(FIXTURES / "success.synthetic.json").read_bytes())


async def test_sends_bearer_key_and_chat_body() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return _ok()

    result = await _provider(httpx2.MockTransport(handler)).complete(CALL)

    assert isinstance(result, Ok)
    request = seen[0]
    assert str(request.url) == "https://router.test/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert KEY not in str(request.url)
    body = json.loads(request.content)
    assert body["model"] == "anthropic/claude-haiku-5.5"
    assert body["messages"] == [
        {"role": "system", "content": CALL.system},
        {"role": "user", "content": CALL.prompt},
    ]
    assert body["response_format"] == {"type": "json_object"}
    assert body["max_completion_tokens"] == 4096


async def test_sends_no_tools_and_no_model_fallback_list() -> None:
    seen: list[bytes] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request.content)
        return _ok()

    await _provider(httpx2.MockTransport(handler)).complete(CALL)

    body = json.loads(seen[0])
    assert "tools" not in body
    assert "models" not in body  # a router must not swap in another model silently


async def test_network_failure_is_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection refused", request=request)

    result = await _provider(httpx2.MockTransport(handler)).complete(CALL)

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert KEY not in result.error.message


async def test_health_is_false_on_bad_key() -> None:
    provider = _provider(httpx2.MockTransport(lambda _: httpx2.Response(401)))

    assert not await provider.health()
