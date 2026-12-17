"""`OpenAiCompatibleLlmProvider`: any service that speaks OpenAI's `/chat/completions` format.

It adapts a wire format, not a company (ADR 0008): AICredits today, OpenAI or Ollama later, chosen
by `base_url` + `model` in config. Service-specific extras stay out of this file.

- The key goes in `Authorization: Bearer`, never in the URL, so it can't end up in logs.
- JSON mode only (`response_format: json_object`): strict `json_schema` isn't supported by every
  model behind a router, and the gateway already puts the schema in the prompt and validates it.
- No `models` list is sent, so a router can't silently answer with a different model; the mapper
  reports the model the response names, so logs show who really answered.
- No tools are offered: the model can only read the prompt and answer (CLAUDE.md §10).
"""

import httpx2

from pagerless.core.config import OpenAiCompatibleSettings
from pagerless.core.result import Err, Result
from pagerless.domain.llm import LlmCompletion
from pagerless.integrations.llm.base import LlmCall, LlmCapabilities
from pagerless.integrations.llm.mappers import OpenAiCompatibleMapper
from pagerless.integrations.llm.providers.http import JsonHttpClient

PROVIDER_NAME = "openai_compatible"


class OpenAiCompatibleLlmProvider:
    def __init__(
        self,
        settings: OpenAiCompatibleSettings,
        api_key: str,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        headers = {"Authorization": f"Bearer {api_key}"}
        self._http = JsonHttpClient(PROVIDER_NAME, headers, transport)
        self._mapper = OpenAiCompatibleMapper(PROVIDER_NAME, settings.model)

    @property
    def name(self) -> str:
        return PROVIDER_NAME

    @property
    def capabilities(self) -> LlmCapabilities:
        # A router in front of the model vendors is not the vendor's own API.
        return LlmCapabilities(is_official=False, is_offline=False, has_native_json_schema=False)

    async def complete(self, call: LlmCall) -> Result[LlmCompletion]:
        url = f"{self._settings.base_url}/chat/completions"
        body: dict[str, object] = {
            "model": self._settings.model,
            "messages": [
                {"role": "system", "content": call.system},
                {"role": "user", "content": call.prompt},
            ],
            "response_format": {"type": "json_object"},
            # Reasoning models spend thinking tokens from this same budget.
            "max_completion_tokens": self._settings.max_output_tokens,
        }
        response = await self._http.send("POST", url, body)
        if isinstance(response, Err):
            return response
        return self._mapper.to_completion(response.status_code, response.content)

    async def health(self) -> bool:
        url = f"{self._settings.base_url}/models"
        response = await self._http.send("GET", url)
        return not isinstance(response, Err) and response.is_success
