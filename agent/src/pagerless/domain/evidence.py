"""The evidence bundle: everything the agents may reason over, gathered by plain code first.

Every item has an `id` so findings can cite it, and code can reject citations that point nowhere.
Log examples, messages and summaries are untrusted text: size-limited here, delimited in prompts.
"""

from collections.abc import Mapping
from enum import StrEnum
from typing import Self

from pydantic import AwareDatetime, Field, model_validator

from pagerless.domain.alert import Alert
from pagerless.domain.base import (
    CommitSha,
    Count,
    DomainModel,
    EvidenceId,
    LongText,
    ShortText,
)

MAX_METRIC_POINTS = 720  # 30 min at a 2.5 s step; enough resolution, bounded prompt size
MAX_LOG_EXAMPLES = 3
MAX_STACK_FRAMES = 50
MAX_ITEMS_PER_KIND = 100


class EvidenceSource(StrEnum):
    METRICS = "metrics"
    LOGS = "logs"
    TRACES = "traces"
    CHANGES = "changes"
    CODE = "code"


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class ChangeKind(StrEnum):
    DEPLOY = "deploy"
    CONFIG = "config"
    INFRA = "infra"


class TimeWindow(DomainModel):
    start: AwareDatetime
    end: AwareDatetime

    @model_validator(mode="after")
    def _end_after_start(self) -> Self:
        if self.end <= self.start:
            raise ValueError("window end must be after start")
        return self


class MetricPoint(DomainModel):
    at: AwareDatetime
    value: float


class MetricSeries(DomainModel):
    """A named series, already resolved; the backend's query language never reaches the domain."""

    id: EvidenceId
    name: ShortText
    unit: ShortText
    service: ShortText
    labels: Mapping[ShortText, ShortText] = Field(default_factory=dict)
    points: tuple[MetricPoint, ...] = Field(max_length=MAX_METRIC_POINTS)


class LogPattern(DomainModel):
    """Error logs grouped by template (Drain3), so agents see shapes and counts, not raw floods."""

    id: EvidenceId
    service: ShortText
    level: LogLevel
    template: LongText
    count: Count
    first_seen: AwareDatetime
    last_seen: AwareDatetime
    examples: tuple[LongText, ...] = Field(default=(), max_length=MAX_LOG_EXAMPLES)


class StackFrame(DomainModel):
    file_path: ShortText
    line: Count
    function: ShortText


class StackTrace(DomainModel):
    id: EvidenceId
    service: ShortText
    exception_type: ShortText
    message: LongText
    count: Count
    frames: tuple[StackFrame, ...] = Field(max_length=MAX_STACK_FRAMES)
    trace_id: ShortText | None = None


class Change(DomainModel):
    id: EvidenceId
    kind: ChangeKind
    service: ShortText
    at: AwareDatetime
    summary: LongText
    commit_sha: CommitSha | None = None


class EvidenceBundle(DomainModel):
    """Read-only input to every agent. A source that failed is listed, never silently empty."""

    alert: Alert
    window: TimeWindow
    live_commit: CommitSha | None
    metrics: tuple[MetricSeries, ...] = Field(default=(), max_length=MAX_ITEMS_PER_KIND)
    log_patterns: tuple[LogPattern, ...] = Field(default=(), max_length=MAX_ITEMS_PER_KIND)
    stack_traces: tuple[StackTrace, ...] = Field(default=(), max_length=MAX_ITEMS_PER_KIND)
    changes: tuple[Change, ...] = Field(default=(), max_length=MAX_ITEMS_PER_KIND)
    missing_sources: frozenset[EvidenceSource] = frozenset()

    @property
    def evidence_ids(self) -> frozenset[str]:
        return frozenset(item.id for item in self._items())

    def _items(self) -> tuple[MetricSeries | LogPattern | StackTrace | Change, ...]:
        return (*self.metrics, *self.log_patterns, *self.stack_traces, *self.changes)

    @model_validator(mode="after")
    def _ids_unique(self) -> Self:
        ids = [item.id for item in self._items()]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"evidence ids must be unique, duplicated: {duplicates}")
        return self
