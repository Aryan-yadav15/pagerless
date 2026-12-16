from datetime import UTC, datetime

from pagerless.core.breaker import CircuitBreaker
from pagerless.core.clock import ManualClock

T0 = datetime(2026, 12, 16, tzinfo=UTC)


def _breaker(clock: ManualClock) -> CircuitBreaker:
    return CircuitBreaker(clock, failure_threshold=2, reset_after_s=30)


def test_opens_after_threshold_failures() -> None:
    breaker = _breaker(ManualClock(T0))

    breaker.record_failure()
    assert breaker.state == "closed"
    breaker.record_failure()

    assert breaker.is_open
    assert breaker.state == "open"


def test_half_opens_after_reset_pause() -> None:
    clock = ManualClock(T0)
    breaker = _breaker(clock)
    breaker.record_failure()
    breaker.record_failure()

    clock.advance(30)

    assert breaker.state == "half_open"
    assert not breaker.is_open


def test_half_open_failure_reopens_immediately() -> None:
    clock = ManualClock(T0)
    breaker = _breaker(clock)
    breaker.record_failure()
    breaker.record_failure()
    clock.advance(30)

    breaker.record_failure()

    assert breaker.is_open


def test_success_closes() -> None:
    breaker = _breaker(ManualClock(T0))
    breaker.record_failure()
    breaker.record_failure()

    breaker.record_success()

    assert breaker.state == "closed"
