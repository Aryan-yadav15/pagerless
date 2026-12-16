"""What agents send to and get back from a language model, independent of the provider."""

from pydantic import Field

from pagerless.domain.base import Count, DomainModel, ShortText

MAX_SYSTEM_CHARS = 50_000
MAX_PROMPT_CHARS = 400_000


class LlmRequest(DomainModel):
    """`prompt_version` names the prompt file (e.g. `infra_agent.v1`) so every call is traceable."""

    prompt_version: ShortText
    system: str = Field(min_length=1, max_length=MAX_SYSTEM_CHARS)
    prompt: str = Field(min_length=1, max_length=MAX_PROMPT_CHARS)


class Prompt(DomainModel):
    """A versioned prompt file's content. `id` is the file stem, e.g. `infra_agent.v1`."""

    id: ShortText
    text: str = Field(min_length=1, max_length=MAX_SYSTEM_CHARS)


class LlmUsage(DomainModel):
    input_tokens: Count = 0
    output_tokens: Count = 0
    cost_micros: Count = 0


class LlmCompletion(DomainModel):
    """The model's raw text answer; the gateway, not the provider, validates it against a schema."""

    text: str
    model: ShortText
    usage: LlmUsage = LlmUsage()
