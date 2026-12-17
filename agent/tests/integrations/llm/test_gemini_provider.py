"""Runs the real HTTP path against `httpx2.MockTransport`: no network, no model."""

import json
from pathlib import Path

import httpx2

from pagerless.core.config import GeminiSettings
from pagerless.core.errors import ProviderError
from pagerless.core.result import Err, Ok
from pagerless.integrations.llm.base import LlmCall
from pagerless.integrations.llm.providers.gemini import GeminiLlmProvider

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "gemini"
KEY = "test-key-123"
CALL = LlmCall(
    prompt_version="test_agent.v1",
    system="You are an SRE.",
    prompt="<evidence>redis refused</evidence>",
    response_schema={"type": "object"},
)


def _provider(handler: httpx2.MockTransport) -> GeminiLlmProvider:
    return GeminiLlmProvider(GeminiSettings(model="gemini-test"), KEY, transport=handler)


def _ok() -> httpx2.Response:
    return httpx2.Response(200, content=(FIXTURES / "success.synthetic.json").read_bytes())


async def test_sends_key_in_header_and_prompt_in_body() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return _ok()

    result = await _provider(httpx2.MockTransport(handler)).complete(CALL)

    assert isinstance(result, Ok)
    request = seen[0]
    assert request.url.path.endswith("/models/gemini-test:generateContent")
    assert request.headers["x-goog-api-key"] == KEY
    assert KEY not in str(request.url)
    body = json.loads(request.content)
    assert body["systemInstruction"]["parts"][0]["text"] == CALL.system
    assert body["contents"][0]["parts"][0]["text"] == CALL.prompt
    assert body["generationConfig"] == {"responseMimeType": "application/json"}
    assert "tools" not in body


async def test_network_failure_is_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("connection refused", request=request)

    result = await _provider(httpx2.MockTransport(handler)).complete(CALL)

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert KEY not in result.error.message


async def test_health_is_false_on_bad_key() -> None:
    provider = _provider(httpx2.MockTransport(lambda _: httpx2.Response(400)))

    assert not await provider.health()
