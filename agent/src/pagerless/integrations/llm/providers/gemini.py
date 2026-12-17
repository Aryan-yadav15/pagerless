"""`GeminiLlmProvider`: Google's Gemini API, one `generateContent` HTTP call per prompt.

- The key goes in the `x-goog-api-key` header, never in the URL, so it can't end up in logs.
- JSON mode only (`responseMimeType`). The schema itself is already in the prompt (the gateway
  writes it there) and the gateway validates the answer, so no Gemini-specific schema dialect.
- No tools are offered: the model can only read the prompt and answer (CLAUDE.md §10).
- Unpaid-tier prompts may be used by Google to improve its products: lab data only.
"""

import httpx2

from pagerless.core.config import GeminiSettings
from pagerless.core.result import Err, Result
from pagerless.domain.llm import LlmCompletion
from pagerless.integrations.llm.base import LlmCall, LlmCapabilities
from pagerless.integrations.llm.mappers import GeminiMapper
from pagerless.integrations.llm.providers.http import JsonHttpClient

PROVIDER_NAME = "gemini"


class GeminiLlmProvider:
    def __init__(
        self,
        settings: GeminiSettings,
        api_key: str,
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._http = JsonHttpClient(PROVIDER_NAME, {"x-goog-api-key": api_key}, transport)
        self._mapper = GeminiMapper(PROVIDER_NAME, settings.model)

    @property
    def name(self) -> str:
        return PROVIDER_NAME

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(is_official=True, is_offline=False, has_native_json_schema=False)

    async def complete(self, call: LlmCall) -> Result[LlmCompletion]:
        url = f"{self._settings.base_url}/models/{self._settings.model}:generateContent"
        body: dict[str, object] = {
            "systemInstruction": {"parts": [{"text": call.system}]},
            "contents": [{"role": "user", "parts": [{"text": call.prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        }
        response = await self._http.send("POST", url, body)
        if isinstance(response, Err):
            return response
        return self._mapper.to_completion(response.status_code, response.content)

    async def health(self) -> bool:
        url = f"{self._settings.base_url}/models/{self._settings.model}"
        response = await self._http.send("GET", url)
        return not isinstance(response, Err) and response.is_success
