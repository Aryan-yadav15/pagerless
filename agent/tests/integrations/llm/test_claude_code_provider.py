"""Runs the real subprocess path against a stub `claude` script: no network, no model."""

import asyncio
import os
from pathlib import Path

import pytest

from pagerless.core.clock import SystemClock
from pagerless.core.config import ClaudeCodeSettings
from pagerless.core.errors import ProviderError
from pagerless.core.result import Err, Ok
from pagerless.integrations.llm.base import LlmCall
from pagerless.integrations.llm.providers.claude_code import ClaudeCodeLlmProvider

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "claude_code"
CALL = LlmCall(
    prompt_version="test_agent.v1",
    system="You are an SRE.",
    prompt="<evidence>redis refused</evidence>",
    response_schema={"type": "object"},
)


def _stub(tmp_path: Path, body: str) -> ClaudeCodeLlmProvider:
    script = tmp_path / "claude"
    script.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    script.chmod(0o755)
    return ClaudeCodeLlmProvider(ClaudeCodeSettings(binary=str(script)))


async def test_success_returns_completion(tmp_path: Path) -> None:
    provider = _stub(tmp_path, f"cat > /dev/null\ncat '{FIXTURES / 'success.json'}'")

    result = await provider.complete(CALL)

    assert isinstance(result, Ok)
    assert result.value.model == "claude-opus-5-5"


async def test_prompt_goes_on_stdin_and_tools_are_disabled(tmp_path: Path) -> None:
    args, stdin, cwd = tmp_path / "args.txt", tmp_path / "stdin.txt", tmp_path / "cwd.txt"
    body = "\n".join(
        [
            f"printf '%s\\n' \"$@\" > '{args}'",
            f"cat > '{stdin}'",
            f"pwd > '{cwd}'",
            f"cat '{FIXTURES / 'success.json'}'",
        ]
    )
    provider = _stub(tmp_path, body)

    await provider.complete(CALL)

    argv = args.read_text().split("\n")
    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--setting-sources") + 1] == ""
    assert "--no-session-persistence" in argv
    assert CALL.prompt not in argv
    assert stdin.read_text() == CALL.prompt
    assert "pagerless-llm-" in cwd.read_text()


async def test_non_zero_exit_is_provider_error(tmp_path: Path) -> None:
    provider = _stub(tmp_path, "echo 'not logged in' >&2\nexit 2")

    result = await provider.complete(CALL)

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert "not logged in" in result.error.message


async def test_missing_binary_is_provider_error() -> None:
    provider = ClaudeCodeLlmProvider(ClaudeCodeSettings(binary="/nonexistent/claude"))

    result = await provider.complete(CALL)

    assert isinstance(result, Err)
    assert isinstance(result.error, ProviderError)
    assert not await provider.health()


async def test_cancelled_call_kills_the_process(tmp_path: Path) -> None:
    pid_file = tmp_path / "pid"
    provider = _stub(
        tmp_path, f"echo $$ > '{pid_file}.tmp'\nmv '{pid_file}.tmp' '{pid_file}'\nexec sleep 30"
    )
    task = asyncio.create_task(provider.complete(CALL))
    while not pid_file.exists():
        await SystemClock().sleep(0.01)

    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task

    with pytest.raises(ProcessLookupError):
        os.kill(int(pid_file.read_text()), 0)
