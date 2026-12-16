"""`LlmGateway`: the only way agents reach a model (CLAUDE.md §3, §10).

Per call: providers in configured order → skip open breakers → concurrency cap → timeout →
parse and validate against the caller's schema → one retry carrying the validation error.
A schema violation after the retry is returned as is; only provider failures fall through.
"""

import asyncio
import json
from collections.abc import Sequence

from pydantic import BaseModel, ValidationError

from pagerless.core.breaker import CircuitBreaker
from pagerless.core.clock import Clock
from pagerless.core.config import LlmSettings
from pagerless.core.errors import (
    AllProvidersFailed,
    AppError,
    ProviderError,
    SchemaViolation,
    Timeout,
)
from pagerless.core.logging import get_logger
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.llm import LlmCompletion, LlmRequest
from pagerless.integrations.llm.base import LlmCall, LlmProvider

DOMAIN = "llm"
MAX_ERROR_CHARS = 2000

SCHEMA_INSTRUCTION = (
    "Reply with exactly one JSON object and nothing else. "
    "It must validate against this JSON Schema:\n<response_schema>\n{schema}\n</response_schema>"
)
CORRECTION_INSTRUCTION = (
    "Your previous answer did not validate against the schema.\n"
    "<validation_errors>\n{errors}\n</validation_errors>\n"
    "<previous_answer>\n{answer}\n</previous_answer>\n"
    "Reply again with only the corrected JSON object."
)


class LlmGateway:
    def __init__(
        self, providers: Sequence[LlmProvider], settings: LlmSettings, clock: Clock
    ) -> None:
        self._providers = tuple(providers)
        self._settings = settings
        self._clock = clock
        self._breakers = {
            p.name: CircuitBreaker(clock, settings.breaker_failures, settings.breaker_reset_s)
            for p in self._providers
        }
        self._slots = asyncio.Semaphore(settings.max_concurrency)
        self._log = get_logger(__name__)

    async def generate[T: BaseModel](self, request: LlmRequest, schema: type[T]) -> Result[T]:
        """Ask for an answer shaped like `schema`. Returns a validated instance or a typed error."""
        causes: list[AppError] = []
        for provider in self._providers:
            if self._breakers[provider.name].is_open:
                causes.append(ProviderError(message="circuit open", provider=provider.name))
                continue
            result = await self._generate_with(provider, request, schema)
            if isinstance(result, Ok) or isinstance(result.error, SchemaViolation):
                return result
            causes.append(result.error)
        message = f"no llm provider answered {request.prompt_version}"
        return Err(AllProvidersFailed(message=message, domain=DOMAIN, causes=tuple(causes)))

    async def _generate_with[T: BaseModel](
        self, provider: LlmProvider, request: LlmRequest, schema: type[T]
    ) -> Result[T]:
        call = _first_call(request, schema)
        first = await self._call(provider, call)
        if isinstance(first, Err):
            return first
        parsed = _parse(first.value.text, schema)
        if not isinstance(parsed, str):
            return Ok(parsed, meta=_meta(provider.name, [first]))

        second = await self._call(provider, _correction_call(call, first.value.text, parsed))
        if isinstance(second, Err):
            return second
        reparsed = _parse(second.value.text, schema)
        if isinstance(reparsed, str):
            return Err(SchemaViolation(message=f"{request.prompt_version}: {reparsed}"))
        return Ok(reparsed, meta=_meta(provider.name, [first, second]))

    async def _call(self, provider: LlmProvider, call: LlmCall) -> Result[LlmCompletion]:
        async with self._slots:
            started = self._clock.now()
            try:
                async with asyncio.timeout(self._settings.timeout_s):
                    result = await provider.complete(call)
            except TimeoutError:
                result = Err(
                    Timeout(message=f"{provider.name} exceeded {self._settings.timeout_s}s")
                )
            latency_ms = int((self._clock.now() - started).total_seconds() * 1000)

        breaker = self._breakers[provider.name]
        if isinstance(result, Ok):
            breaker.record_success()
            result = Ok(result.value, meta={"latency_ms": str(latency_ms)})
        else:
            breaker.record_failure()
        self._log_call(provider.name, call, result, latency_ms, breaker.state)
        return result

    def _log_call(
        self,
        provider: str,
        call: LlmCall,
        result: Result[LlmCompletion],
        latency_ms: int,
        breaker_state: str,
    ) -> None:
        """Metadata only: prompts and answers can hold log payloads, which never go to logs."""
        fields: dict[str, object] = {
            "domain": DOMAIN,
            "provider": provider,
            "prompt_version": call.prompt_version,
            "latency_ms": latency_ms,
            "breaker": breaker_state,
        }
        if isinstance(result, Ok):
            usage = result.value.usage
            self._log.info(
                "llm.call",
                **fields,
                result="ok",
                model=result.value.model,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                cost_micros=usage.cost_micros,
            )
        else:
            self._log.warning("llm.call", **fields, result=result.error.code)


def _first_call(request: LlmRequest, schema: type[BaseModel]) -> LlmCall:
    json_schema = schema.model_json_schema()
    instruction = SCHEMA_INSTRUCTION.format(schema=json.dumps(json_schema))
    return LlmCall(
        prompt_version=request.prompt_version,
        system=request.system,
        prompt=f"{request.prompt}\n\n{instruction}",
        response_schema=json_schema,
    )


def _correction_call(call: LlmCall, answer: str, errors: str) -> LlmCall:
    correction = CORRECTION_INSTRUCTION.format(errors=errors, answer=answer[:MAX_ERROR_CHARS])
    return LlmCall(
        prompt_version=call.prompt_version,
        system=call.system,
        prompt=f"{call.prompt}\n\n{correction}",
        response_schema=call.response_schema,
    )


def _parse[T: BaseModel](text: str, schema: type[T]) -> T | str:
    """The validated model, or a short description of why it failed (fed back to the model)."""
    try:
        return schema.model_validate_json(_extract_json(text))
    except ValidationError as exc:
        errors = [
            {"loc": ".".join(map(str, e["loc"])), "msg": e["msg"]}
            for e in exc.errors(include_url=False, include_input=False)
        ]
        return json.dumps(errors)[:MAX_ERROR_CHARS]


def _extract_json(text: str) -> str:
    """Models sometimes wrap JSON in prose or ``` fences; keep the outermost object."""
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if 0 <= start < end else text


def _meta(provider: str, attempts: Sequence[Ok[LlmCompletion]]) -> dict[str, str]:
    last = attempts[-1].value
    return {
        "provider": provider,
        "model": last.model,
        "attempts": str(len(attempts)),
        "latency_ms": str(sum(int(a.meta["latency_ms"]) for a in attempts)),
        "input_tokens": str(sum(a.value.usage.input_tokens for a in attempts)),
        "output_tokens": str(sum(a.value.usage.output_tokens for a in attempts)),
        "cost_micros": str(sum(a.value.usage.cost_micros for a in attempts)),
    }
