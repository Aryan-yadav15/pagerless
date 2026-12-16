"""Contract every `LlmProvider` must meet (CLAUDE.md §11). Add new providers to `FACTORIES`."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pagerless.core.clock import ManualClock
from pagerless.core.config import ClaudeCodeSettings
from pagerless.core.result import Ok
from pagerless.integrations.llm.base import LlmCall, LlmProvider
from pagerless.integrations.llm.providers.claude_code import ClaudeCodeLlmProvider
from pagerless.integrations.llm.providers.fake import FakeLlmProvider

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "claude_code"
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
    script.write_text(f"#!/bin/sh\ncat > /dev/null\ncat '{FIXTURES / 'success.json'}'\n")
    script.chmod(0o755)
    return ClaudeCodeLlmProvider(ClaudeCodeSettings(binary=str(script)))


FACTORIES: dict[str, Callable[[Path], LlmProvider]] = {
    "fake": _fake,
    "claude_code": _claude_code,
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
