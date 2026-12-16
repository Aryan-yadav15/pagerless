"""Raw provider output → `LlmCompletion`. The only place that knows each provider's wire format."""

import json
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pagerless.core.errors import ProviderError, RateLimited
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.llm import LlmCompletion, LlmUsage

HTTP_TOO_MANY_REQUESTS = 429
MAX_DETAIL_CHARS = 300


class ClaudeCodeUsageDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0
    output_tokens: int = 0


class ClaudeCodeResultDto(BaseModel):
    """The `claude -p --output-format json` envelope. Extra fields ignored: the CLI adds many."""

    model_config = ConfigDict(extra="ignore")

    type: str
    subtype: str
    is_error: bool
    result: str | None = None
    structured_output: dict[str, object] | None = None
    api_error_status: int | None = None
    total_cost_usd: float | None = None
    usage: ClaudeCodeUsageDto = ClaudeCodeUsageDto()
    model_usage: dict[str, object] = Field(default_factory=dict, alias="modelUsage")


class ClaudeCodeMapper:
    def __init__(self, provider: str) -> None:
        self._provider = provider

    def to_completion(self, stdout: bytes) -> Result[LlmCompletion]:
        try:
            dto = ClaudeCodeResultDto.model_validate_json(stdout)
        except ValidationError:
            return self._error(f"unexpected output: {stdout[:MAX_DETAIL_CHARS]!r}")
        if dto.api_error_status == HTTP_TOO_MANY_REQUESTS:
            return Err(RateLimited(message=f"{self._provider}: usage limit reached"))
        if dto.is_error or dto.subtype != "success":
            detail = (dto.result or "")[:MAX_DETAIL_CHARS]
            return self._error(f"{dto.subtype} (status {dto.api_error_status}): {detail}")
        text = json.dumps(dto.structured_output) if dto.structured_output else dto.result
        if not text:
            return self._error("empty result")
        return Ok(LlmCompletion(text=text, model=_model(dto), usage=_usage(dto)))

    def _error(self, message: str) -> Err:
        return Err(ProviderError(message=message, provider=self._provider))


def _model(dto: ClaudeCodeResultDto) -> str:
    return next(iter(dto.model_usage), "unknown")


def _usage(dto: ClaudeCodeResultDto) -> LlmUsage:
    u = dto.usage
    cost = Decimal(str(dto.total_cost_usd or 0)) * 1_000_000
    return LlmUsage(
        input_tokens=u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens,
        output_tokens=u.output_tokens,
        cost_micros=int(cost.quantize(Decimal(1), rounding=ROUND_HALF_UP)),
    )
