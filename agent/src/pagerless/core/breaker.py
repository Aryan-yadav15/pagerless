"""Circuit breaker: stop calling a provider that keeps failing, then probe it again after a pause.

Closed → (N failures in a row) → open → (reset_after_s) → half-open: one call decides.
"""

from datetime import datetime, timedelta

from pagerless.core.clock import Clock


class CircuitBreaker:
    def __init__(self, clock: Clock, failure_threshold: int, reset_after_s: float) -> None:
        self._clock = clock
        self._failure_threshold = failure_threshold
        self._reset_after = timedelta(seconds=reset_after_s)
        self._failures = 0
        self._opened_at: datetime | None = None

    @property
    def is_open(self) -> bool:
        """True while open; becomes False (half-open) once the reset pause has passed."""
        if self._opened_at is None:
            return False
        return self._clock.now() - self._opened_at < self._reset_after

    @property
    def state(self) -> str:
        if self._opened_at is None:
            return "closed"
        return "open" if self.is_open else "half_open"

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self._failure_threshold or self._opened_at is not None:
            self._opened_at = self._clock.now()
