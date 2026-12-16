"""The provider protocol for the LLM domain. Adding a provider = implement this + a mapper."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from pagerless.core.result import Result
from pagerless.domain.llm import LlmCompletion


@dataclass(frozen=True, slots=True)
class LlmCapabilities:
    is_official: bool
    is_offline: bool
    has_native_json_schema: bool


@dataclass(frozen=True, slots=True)
class LlmCall:
    """One prompt as sent to a provider. `response_schema` is for providers with native support;
    the gateway has already written the schema into `prompt` for everyone else."""

    prompt_version: str
    system: str
    prompt: str
    response_schema: Mapping[str, object]


class LlmProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def capabilities(self) -> LlmCapabilities: ...

    async def complete(self, call: LlmCall) -> Result[LlmCompletion]:
        """Return the model's text or a typed error. Never raises."""
        ...

    async def health(self) -> bool: ...
