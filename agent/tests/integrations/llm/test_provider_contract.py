"""Contract every `LlmProvider` must meet (CLAUDE.md §11). Add new providers to `FACTORIES`."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx2
import pytest

from pagerless.core.clock import ManualClock
from pagerless.core.config import ClaudeCodeSettings, GeminiSettings, OpenAiCompatibleSettings
from pagerless.core.result import Ok
from pagerless.integrations.llm.base import LlmCall, LlmProvider
from pagerless.integrations.llm.providers.claude_code import ClaudeCodeLlmProvider
from pagerless.integrations.llm.providers.fake import FakeLlmProvider
from pagerless.integrations.llm.providers.gemini import GeminiLlmProvider
from pagerless.integrations.llm.providers.openai_compatible import OpenAiCompatibleLlmProvider

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
CALL = LlmCall(
    prompt_version="test_agent.v1",
    system="You are an SRE.",
    prompt="<evidence/>",
    response_schema={"type": "object"},
)


def _fake(_: Path) -> LlmProvider:
    clock = ManualClock(datetime(2026, 12, 16, tzinfo=UTC))
    return FakeLlmProvider({CALL.prompt_version: ['{"cause": "x"}']}, clock=clock)


def _claude_code(tmp_path: Path) -> LlmProvider:
    script = tmp_path / "claude"
    fixture = FIXTURES / "claude_code" / "success.json"
    script.write_text(f"#!/bin/sh\ncat > /dev/null\ncat '{fixture}'\n")
    script.chmod(0o755)
    return ClaudeCodeLlmProvider(ClaudeCodeSettings(binary=str(script)))


def _gemini(_: Path) -> LlmProvider:
    body = (FIXTURES / "gemini" / "success.synthetic.json").read_bytes()
    transport = httpx2.MockTransport(lambda _: httpx2.Response(200, content=body))
    return GeminiLlmProvider(GeminiSettings(), "test-key", transport=transport)


def _openai_compatible(_: Path) -> LlmProvider:
    body = (FIXTURES / "openai_compatible" / "success.synthetic.json").read_bytes()
    transport = httpx2.MockTransport(lambda _: httpx2.Response(200, content=body))
    return OpenAiCompatibleLlmProvider(OpenAiCompatibleSettings(), "test-key", transport=transport)


FACTORIES: dict[str, Callable[[Path], LlmProvider]] = {
    "fake": _fake,
    "claude_code": _claude_code,
    "gemini": _gemini,
    "openai_compatible": _openai_compatible,
}


@pytest.fixture(params=sorted(FACTORIES))
def provider(request: pytest.FixtureRequest, tmp_path: Path) -> LlmProvider:
    return FACTORIES[request.param](tmp_path)


async def test_returns_json_text_and_model(provider: LlmProvider) -> None:
    result = await provider.complete(CALL)

    assert isinstance(result, Ok)
    assert isinstance(json.loads(result.value.text), dict)
    assert result.value.model


async def test_is_healthy(provider: LlmProvider) -> None:
    assert await provider.health()


def test_declares_name_and_capabilities(provider: LlmProvider) -> None:
    assert provider.name
    assert isinstance(provider.capabilities.is_official, bool)
