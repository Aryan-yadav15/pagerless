"""Raw provider output → `LlmCompletion`. The only place that knows each provider's wire format."""

import json
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pagerless.core.errors import ProviderError, RateLimited
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.llm import LlmCompletion, LlmUsage

HTTP_OK = 200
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


class GeminiPartDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    text: str | None = None
    thought: bool = False


class GeminiContentDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    parts: list[GeminiPartDto] = Field(default_factory=list)


class GeminiCandidateDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: GeminiContentDto = GeminiContentDto()
    finish_reason: str | None = Field(default=None, alias="finishReason")


class GeminiUsageDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    prompt_token_count: int = Field(default=0, alias="promptTokenCount")
    candidates_token_count: int = Field(default=0, alias="candidatesTokenCount")
    thoughts_token_count: int = Field(default=0, alias="thoughtsTokenCount")


class GeminiPromptFeedbackDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    block_reason: str | None = Field(default=None, alias="blockReason")


class GeminiResponseDto(BaseModel):
    """The `generateContent` response body. Extra fields ignored."""

    model_config = ConfigDict(extra="ignore")

    candidates: list[GeminiCandidateDto] = Field(default_factory=list)
    usage_metadata: GeminiUsageDto = Field(default=GeminiUsageDto(), alias="usageMetadata")
    model_version: str | None = Field(default=None, alias="modelVersion")
    prompt_feedback: GeminiPromptFeedbackDto | None = Field(default=None, alias="promptFeedback")


class GeminiMapper:
    """HTTP status + body → `LlmCompletion`. The response carries no price, so cost is 0."""

    def __init__(self, provider: str, model: str) -> None:
        self._provider = provider
        self._model = model

    def to_completion(self, status: int, body: bytes) -> Result[LlmCompletion]:
        dto = self._parse(status, body)
        if isinstance(dto, Err):
            return dto
        text = self._text(dto)
        if isinstance(text, Err):
            return text
        usage = dto.usage_metadata
        return Ok(
            LlmCompletion(
                text=text,
                model=dto.model_version or self._model,
                usage=LlmUsage(
                    input_tokens=usage.prompt_token_count,
                    # Thinking tokens are billed as output.
                    output_tokens=usage.candidates_token_count + usage.thoughts_token_count,
                ),
            )
        )

    def _parse(self, status: int, body: bytes) -> GeminiResponseDto | Err:
        if error := _http_error(self._provider, status, body):
            return error
        try:
            return GeminiResponseDto.model_validate_json(body)
        except ValidationError:
            return self._error(f"unexpected output: {body[:MAX_DETAIL_CHARS]!r}")

    def _text(self, dto: GeminiResponseDto) -> str | Err:
        """The answer text, skipping thought parts; blocked, cut-off or empty answers are errors."""
        if dto.prompt_feedback and dto.prompt_feedback.block_reason:
            return self._error(f"prompt blocked: {dto.prompt_feedback.block_reason}")
        if not dto.candidates:
            return self._error("no candidates")
        candidate = dto.candidates[0]
        if candidate.finish_reason != "STOP":
            return self._error(f"finish reason {candidate.finish_reason}")
        text = "".join(p.text for p in candidate.content.parts if p.text and not p.thought)
        return text or self._error("empty result")

    def _error(self, message: str) -> Err:
        return Err(ProviderError(message=message, provider=self._provider))


class OpenAiCompatibleMessageDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    content: str | None = None


class OpenAiCompatibleChoiceDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: OpenAiCompatibleMessageDto = OpenAiCompatibleMessageDto()
    finish_reason: str | None = None


class OpenAiCompatibleUsageDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    prompt_tokens: int = 0
    completion_tokens: int = 0


class OpenAiCompatibleErrorDto(BaseModel):
    model_config = ConfigDict(extra="ignore")

    message: str = ""


class OpenAiCompatibleResponseDto(BaseModel):
    """The `/chat/completions` body. Extra fields ignored: routers add their own (AICredits adds
    `usage.cost` in INR, which needs a currency on `LlmUsage` before we can use it)."""

    model_config = ConfigDict(extra="ignore")

    model: str | None = None
    choices: list[OpenAiCompatibleChoiceDto] = Field(default_factory=list)
    usage: OpenAiCompatibleUsageDto = OpenAiCompatibleUsageDto()
    error: OpenAiCompatibleErrorDto | None = None


class OpenAiCompatibleMapper:
    """HTTP status + body → `LlmCompletion`. `completion_tokens` already includes reasoning
    tokens. No standard price field, so cost is 0."""

    def __init__(self, provider: str, model: str) -> None:
        self._provider = provider
        self._model = model

    def to_completion(self, status: int, body: bytes) -> Result[LlmCompletion]:
        dto = self._parse(status, body)
        if isinstance(dto, Err):
            return dto
        text = self._text(dto)
        if isinstance(text, Err):
            return text
        usage = LlmUsage(
            input_tokens=dto.usage.prompt_tokens, output_tokens=dto.usage.completion_tokens
        )
        # The model the response names, not the one we asked for: a router may substitute.
        return Ok(LlmCompletion(text=text, model=dto.model or self._model, usage=usage))

    def _parse(self, status: int, body: bytes) -> OpenAiCompatibleResponseDto | Err:
        if error := _http_error(self._provider, status, body):
            return error
        try:
            return OpenAiCompatibleResponseDto.model_validate_json(body)
        except ValidationError:
            return self._error(f"unexpected output: {body[:MAX_DETAIL_CHARS]!r}")

    def _text(self, dto: OpenAiCompatibleResponseDto) -> str | Err:
        """The answer text; an error in a 200 body, a cut-off or an empty answer is an error."""
        if dto.error:
            return self._error(f"error in response: {dto.error.message[:MAX_DETAIL_CHARS]}")
        if not dto.choices:
            return self._error("no choices")
        choice = dto.choices[0]
        if choice.finish_reason != "stop":
            return self._error(f"finish reason {choice.finish_reason}")
        return choice.message.content or self._error("empty result")

    def _error(self, message: str) -> Err:
        return Err(ProviderError(message=message, provider=self._provider))


def _http_error(provider: str, status: int, body: bytes) -> Err | None:
    """A non-200 status as a typed error, or None. The body excerpt names the limit or problem
    (error bodies carry no secrets); keep it for the operator."""
    if status == HTTP_OK:
        return None
    detail = body[:MAX_DETAIL_CHARS].decode(errors="replace")
    if status == HTTP_TOO_MANY_REQUESTS:
        return Err(RateLimited(message=f"{provider}: rate limit or quota: {detail}"))
    return Err(ProviderError(message=f"http {status}: {detail}", provider=provider))
