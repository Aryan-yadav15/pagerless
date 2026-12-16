"""`ClaudeCodeLlmProvider`: one `claude -p` process per call (ADR 0005).

Locked down so the model can only read the prompt and answer:
- `--tools ""`: no tools at all (agents never act; CLAUDE.md §10).
- `--setting-sources ""` + `--strict-mcp-config`: no user hooks, plugins or MCP servers.
- runs in an empty temp dir: no CLAUDE.md or repo files are picked up as context.
- `--no-session-persistence`: nothing written to the session history.
The prompt goes in on stdin (untrusted evidence never becomes a command-line argument).
"""

import asyncio
import json
import tempfile

from pagerless.core.config import ClaudeCodeSettings
from pagerless.core.errors import ProviderError
from pagerless.core.result import Err, Result
from pagerless.domain.llm import LlmCompletion
from pagerless.integrations.llm.base import LlmCall, LlmCapabilities
from pagerless.integrations.llm.mappers import ClaudeCodeMapper

PROVIDER_NAME = "claude_code"
MAX_STDERR_CHARS = 300


class ClaudeCodeLlmProvider:
    def __init__(self, settings: ClaudeCodeSettings) -> None:
        self._settings = settings
        self._mapper = ClaudeCodeMapper(PROVIDER_NAME)

    @property
    def name(self) -> str:
        return PROVIDER_NAME

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(is_official=True, is_offline=False, has_native_json_schema=True)

    async def complete(self, call: LlmCall) -> Result[LlmCompletion]:
        with tempfile.TemporaryDirectory(prefix="pagerless-llm-") as workdir:
            outcome = await self._run(self._argv(call), call.prompt.encode(), workdir)
        if isinstance(outcome, Err):
            return outcome
        return self._mapper.to_completion(outcome)

    async def health(self) -> bool:
        outcome = await self._run([self._settings.binary, "--version"], b"", None)
        return not isinstance(outcome, Err)

    def _argv(self, call: LlmCall) -> list[str]:
        argv = [
            self._settings.binary,
            "-p",
            "--output-format",
            "json",
            "--tools",
            "",
            "--setting-sources",
            "",
            "--strict-mcp-config",
            "--no-session-persistence",
            "--system-prompt",
            call.system,
            "--json-schema",
            json.dumps(call.response_schema),
        ]
        if self._settings.model:
            argv += ["--model", self._settings.model]
        return argv

    async def _run(self, argv: list[str], stdin: bytes, cwd: str | None) -> bytes | Err:
        """Run without a shell; kill the process if the gateway's timeout cancels us."""
        try:
            process = await asyncio.create_subprocess_exec(
                *argv,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
            )
        except OSError as exc:
            return Err(
                ProviderError(message=f"cannot start {argv[0]}: {exc}", provider=PROVIDER_NAME)
            )
        try:
            stdout, stderr = await process.communicate(stdin)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode != 0:
            detail = (stderr or stdout).decode(errors="replace")[:MAX_STDERR_CHARS]
            message = f"exit {process.returncode}: {detail}"
            return Err(ProviderError(message=message, provider=PROVIDER_NAME))
        return stdout
