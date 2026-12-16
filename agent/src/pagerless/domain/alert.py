"""The alert that starts an investigation, normalized from Alertmanager or CloudWatch."""

from collections.abc import Mapping
from enum import StrEnum

from pydantic import AwareDatetime, Field

from pagerless.domain.base import DomainModel, ShortText

MAX_ALERT_LABELS = 50


class AlertSource(StrEnum):
    ALERTMANAGER = "alertmanager"
    CLOUDWATCH = "cloudwatch"
    MANUAL = "manual"


class Severity(StrEnum):
    CRITICAL = "critical"
    WARNING = "warning"
    INFO = "info"


class Alert(DomainModel):
    """`fingerprint` identifies the same alert across re-sends; the store dedupes on it."""

    id: ShortText
    fingerprint: ShortText
    source: AlertSource
    name: ShortText
    service: ShortText
    severity: Severity
    started_at: AwareDatetime
    labels: Mapping[ShortText, ShortText] = Field(default_factory=dict, max_length=MAX_ALERT_LABELS)
