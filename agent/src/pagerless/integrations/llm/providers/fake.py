"""`FakeLlmProvider`: recorded answers keyed by prompt version, so the agent runs offline.

Each prompt version has a queue of answers (text, or an `AppError` to simulate a failure);
the last one repeats. Calls are kept in `calls` so tests can check what was sent.
"""

from collections import deque
from collections.abc import Mapping, Sequence

from pagerless.core.clock import Clock
from pagerless.core.errors import AppError, ProviderError
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.llm import LlmCompletion
from pagerless.integrations.llm.base import LlmCall, LlmCapabilities

FAKE_MODEL = "fake"


class FakeLlmProvider:
    def __init__(
        self,
        responses: Mapping[str, Sequence[str | AppError]],
        clock: Clock,
        delay_s: float = 0.0,
        name: str = "fake",
    ) -> None:
        self._queues = {version: deque(answers) for version, answers in responses.items()}
        self._clock = clock
        self._delay_s = delay_s
        self._name = name
        self.calls: list[LlmCall] = []

    @property
    def name(self) -> str:
        return self._name

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(is_official=True, is_offline=True, has_native_json_schema=False)

    async def complete(self, call: LlmCall) -> Result[LlmCompletion]:
        self.calls.append(call)
        if self._delay_s:
            await self._clock.sleep(self._delay_s)
        queue = self._queues.get(call.prompt_version)
        if not queue:
            message = f"no recorded response for {call.prompt_version}"
            return Err(ProviderError(message=message, provider=self._name))
        answer = queue.popleft() if len(queue) > 1 else queue[0]
        if isinstance(answer, AppError):
            return Err(answer)
        return Ok(LlmCompletion(text=answer, model=FAKE_MODEL))

    async def health(self) -> bool:
        return True
