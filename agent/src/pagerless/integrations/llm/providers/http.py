"""JSON over HTTP for the API-key providers (Gemini, OpenAI-compatible).

Network failures come back as `ProviderError`, never raised. An HTTP error status is not a network
failure: the response is returned so the provider's mapper can read its body.
"""

import httpx2

from pagerless.core.errors import ProviderError
from pagerless.core.result import Err

# The gateway owns the real timeout; this only stops a stuck socket outliving it.
CLIENT_TIMEOUT_S = 300.0


class JsonHttpClient:
    def __init__(
        self,
        provider: str,
        headers: dict[str, str],
        transport: httpx2.AsyncBaseTransport | None = None,
    ) -> None:
        self._provider = provider
        self._headers = headers
        self._transport = transport  # tests pass a MockTransport; None = real network

    async def send(
        self, method: str, url: str, body: dict[str, object] | None = None
    ) -> httpx2.Response | Err:
        try:
            async with httpx2.AsyncClient(
                transport=self._transport, timeout=CLIENT_TIMEOUT_S
            ) as client:
                return await client.request(method, url, headers=self._headers, json=body)
        except httpx2.HTTPError as exc:
            # The exception names the URL, which holds no secret; headers are never included.
            message = f"{type(exc).__name__}: {exc}"
            return Err(ProviderError(message=message, provider=self._provider))
