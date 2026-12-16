from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from pagerless.domain.alert import Alert, AlertSource, Severity
from pagerless.domain.evidence import (
    Change,
    ChangeKind,
    EvidenceBundle,
    EvidenceSource,
    LogLevel,
    LogPattern,
    TimeWindow,
)

T0 = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)


def _alert() -> Alert:
    return Alert(
        id="a1",
        fingerprint="fp1",
        source=AlertSource.ALERTMANAGER,
        name="HighLatency",
        service="lab-api",
        severity=Severity.CRITICAL,
        started_at=T0,
    )


def _pattern(evidence_id: str) -> LogPattern:
    return LogPattern(
        id=evidence_id,
        service="lab-api",
        level=LogLevel.ERROR,
        template="redis connection refused <*>",
        count=120,
        first_seen=T0,
        last_seen=T0 + timedelta(minutes=5),
    )


def _bundle(**overrides: object) -> EvidenceBundle:
    fields: dict[str, object] = {
        "alert": _alert(),
        "window": TimeWindow(start=T0 - timedelta(minutes=30), end=T0),
        "live_commit": "abc1234",
    }
    return EvidenceBundle.model_validate(fields | overrides)


def test_bundle_lists_every_evidence_id() -> None:
    change = Change(
        id="c1", kind=ChangeKind.DEPLOY, service="lab-api", at=T0, summary="deploy abc1234"
    )

    bundle = _bundle(log_patterns=(_pattern("l1"),), changes=(change,))

    assert bundle.evidence_ids == frozenset({"l1", "c1"})


def test_bundle_rejects_duplicate_evidence_ids() -> None:
    with pytest.raises(ValidationError, match="duplicated"):
        _bundle(log_patterns=(_pattern("l1"), _pattern("l1")))


def test_bundle_records_missing_sources() -> None:
    bundle = _bundle(missing_sources=frozenset({EvidenceSource.TRACES}))

    assert EvidenceSource.TRACES in bundle.missing_sources


def test_window_end_must_follow_start() -> None:
    with pytest.raises(ValidationError, match="after start"):
        TimeWindow(start=T0, end=T0)


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValidationError):
        TimeWindow.model_validate({"start": "2026-01-01T00:00:00", "end": T0})


def test_untrusted_text_is_size_limited() -> None:
    with pytest.raises(ValidationError):
        LogPattern.model_validate(_pattern("l1").model_dump() | {"examples": ("x" * 5000,)})


def test_bundle_is_immutable() -> None:
    bundle = _bundle()

    with pytest.raises(ValidationError):
        bundle.__setattr__("live_commit", "def5678")
