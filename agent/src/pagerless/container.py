"""Composition root: settings → providers → gateways → store → use cases.

The only module allowed to import `integrations/<domain>/providers/` (enforced by import-linter).
"""

from collections.abc import Callable
from dataclasses import dataclass

from pagerless.core.clock import Clock, SystemClock
from pagerless.core.config import AgentSettings, LlmProviderName
from pagerless.integrations.llm.base import LlmProvider
from pagerless.integrations.llm.gateway import LlmGateway
from pagerless.integrations.llm.providers.claude_code import ClaudeCodeLlmProvider
from pagerless.integrations.llm.providers.fake import FakeLlmProvider


@dataclass(frozen=True, slots=True)
class Container:
    settings: AgentSettings
    clock: Clock
    llm: LlmGateway


def build_container(settings: AgentSettings) -> Container:
    clock = SystemClock()
    llm = LlmGateway(_llm_providers(settings, clock), settings.llm, clock)
    return Container(settings=settings, clock=clock, llm=llm)


def _llm_providers(settings: AgentSettings, clock: Clock) -> list[LlmProvider]:
    factories: dict[LlmProviderName, Callable[[], LlmProvider]] = {
        LlmProviderName.CLAUDE_CODE: lambda: ClaudeCodeLlmProvider(settings.llm.claude_code),
        # Offline demos load recorded answers here once agents exist (Phase 1, task 5).
        LlmProviderName.FAKE: lambda: FakeLlmProvider(responses={}, clock=clock),
    }
    return [factories[name]() for name in settings.llm.providers]
