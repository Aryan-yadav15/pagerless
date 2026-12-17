"""Composition root: settings → providers → gateways → store → use cases.

The only module allowed to import `integrations/<domain>/providers/` (enforced by import-linter).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import SecretStr

from pagerless.application.agents.infra.agent import PROMPT_ID as INFRA_PROMPT_ID
from pagerless.core.clock import Clock, SystemClock
from pagerless.core.config import AgentSettings, LlmProviderName
from pagerless.core.errors import ConfigError
from pagerless.core.result import Err
from pagerless.domain.llm import Prompt
from pagerless.integrations.llm.base import LlmProvider
from pagerless.integrations.llm.gateway import LlmGateway
from pagerless.integrations.llm.providers.claude_code import ClaudeCodeLlmProvider
from pagerless.integrations.llm.providers.fake import FakeLlmProvider
from pagerless.integrations.llm.providers.gemini import GeminiLlmProvider
from pagerless.integrations.llm.providers.openai_compatible import OpenAiCompatibleLlmProvider
from pagerless.store.prompts import FilePromptRepository

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"
PROMPT_IDS = (INFRA_PROMPT_ID,)


@dataclass(frozen=True, slots=True)
class Container:
    settings: AgentSettings
    clock: Clock
    llm: LlmGateway
    prompts: Mapping[str, Prompt]


def build_container(settings: AgentSettings) -> Container:
    clock = SystemClock()
    llm = LlmGateway(_llm_providers(settings, clock), settings.llm, clock)
    return Container(settings=settings, clock=clock, llm=llm, prompts=_load_prompts())


def _load_prompts() -> dict[str, Prompt]:
    """Fail at startup, not mid-investigation, if a prompt file is missing."""
    repository = FilePromptRepository(PROMPTS_DIR)
    prompts: dict[str, Prompt] = {}
    for prompt_id in PROMPT_IDS:
        result = repository.get(prompt_id)
        if isinstance(result, Err):
            raise ConfigError(result.error.message)
        prompts[prompt_id] = result.value
    return prompts


def _llm_providers(settings: AgentSettings, clock: Clock) -> list[LlmProvider]:
    factories: dict[LlmProviderName, Callable[[], LlmProvider]] = {
        LlmProviderName.CLAUDE_CODE: lambda: ClaudeCodeLlmProvider(settings.llm.claude_code),
        LlmProviderName.GEMINI: lambda: GeminiLlmProvider(
            settings.llm.gemini, _api_key(settings.llm.gemini.api_key, LlmProviderName.GEMINI)
        ),
        LlmProviderName.OPENAI_COMPATIBLE: lambda: OpenAiCompatibleLlmProvider(
            settings.llm.openai_compatible,
            _api_key(settings.llm.openai_compatible.api_key, LlmProviderName.OPENAI_COMPATIBLE),
        ),
        # No recordings here: tests and offline runs build their own FakeLlmProvider.
        LlmProviderName.FAKE: lambda: FakeLlmProvider(responses={}, clock=clock),
    }
    return [factories[name]() for name in settings.llm.providers]


def _api_key(key: SecretStr | None, provider: LlmProviderName) -> str:
    """Fail at startup, naming the variable, when a selected provider has no key."""
    if key is None or not key.get_secret_value():
        variable = f"PAGERLESS_LLM__{provider.upper()}__API_KEY"
        raise ConfigError(f"{variable} is required when providers include {provider}")
    return key.get_secret_value()
