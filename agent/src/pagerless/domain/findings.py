"""What agents conclude: one `Finding` per specialist, ranked `Hypothesis`es in the `Brief`.

"Inconclusive" is a first-class answer (CLAUDE.md §10): a confident guess without evidence is
worse than an honest "don't know", and the benchmark scores it that way.
"""

from collections.abc import Sequence
from enum import StrEnum
from typing import Self

from pydantic import Field, model_validator

from pagerless.domain.base import (
    Confidence,
    DomainModel,
    DurationMs,
    EvidenceId,
    LongText,
    ShortText,
)

MAX_CITATIONS = 20
MAX_HYPOTHESES = 5
MAX_ACTIONS = 5
MAX_PATCH_CHARS = 20_000


class AgentName(StrEnum):
    INFRA = "infra_agent"
    LOGS = "logs_agent"
    CHANGE = "change_agent"
    CODE = "code_agent"
    LEAD = "lead_agent"


class Citation(DomainModel):
    """Points at one bundle item and says what it shows. Code checks the id exists."""

    evidence_id: EvidenceId
    observation: LongText


class FindingStatus(StrEnum):
    SUSPECTED = "suspected"
    INCONCLUSIVE = "inconclusive"


class FindingDraft(DomainModel):
    """What a specialist model returns. Field descriptions reach the model via the JSON Schema."""

    status: FindingStatus = Field(
        description="'suspected' if the evidence points to a cause, else 'inconclusive'."
    )
    suspected_cause: LongText | None = Field(
        description="One or two sentences naming the most likely cause; null if inconclusive."
    )
    evidence: tuple[Citation, ...] = Field(
        default=(),
        max_length=MAX_CITATIONS,
        description="Bundle items that support the cause, by their exact `id`.",
    )
    confidence: Confidence = Field(
        description="0.0-1.0: how strongly the cited evidence supports the cause."
    )

    @model_validator(mode="after")
    def _suspected_needs_cause_and_evidence(self) -> Self:
        if self.status is FindingStatus.SUSPECTED and (
            self.suspected_cause is None or not self.evidence
        ):
            raise ValueError("a suspected finding needs a cause and at least one citation")
        return self

    @property
    def cited_ids(self) -> frozenset[str]:
        return frozenset(c.evidence_id for c in self.evidence)


class Finding(FindingDraft):
    """A draft plus who produced it. `agent` is set by code, never by the model."""

    agent: AgentName

    @classmethod
    def from_draft(cls, agent: AgentName, draft: FindingDraft) -> Self:
        return cls.model_validate(draft.model_dump() | {"agent": agent})


class Hypothesis(DomainModel):
    rank: int = Field(ge=1)
    cause: LongText
    evidence: tuple[Citation, ...] = Field(min_length=1, max_length=MAX_CITATIONS)
    confidence: Confidence
    suggested_actions: tuple[LongText, ...] = Field(default=(), max_length=MAX_ACTIONS)
    owner_hint: ShortText | None = None


class Patch(DomainModel):
    """A draft for a human to review. Never applied by the agent (CLAUDE.md §26)."""

    file_path: ShortText
    unified_diff: str = Field(min_length=1, max_length=MAX_PATCH_CHARS)
    rationale: LongText


class Timings(DomainModel):
    evidence_ms: DurationMs | None = None
    first_update_ms: DurationMs | None = None
    brief_ms: DurationMs | None = None


class BriefStatus(StrEnum):
    RANKED = "ranked"
    INCONCLUSIVE = "inconclusive"


class Brief(DomainModel):
    investigation_id: ShortText
    status: BriefStatus
    hypotheses: tuple[Hypothesis, ...] = Field(default=(), max_length=MAX_HYPOTHESES)
    patch: Patch | None = None
    timings: Timings = Timings()

    @model_validator(mode="after")
    def _ranked_needs_ordered_hypotheses(self) -> Self:
        if self.status is BriefStatus.RANKED and not self.hypotheses:
            raise ValueError("a ranked brief needs at least one hypothesis")
        _check_ranks(self.hypotheses)
        return self


def _check_ranks(hypotheses: Sequence[Hypothesis]) -> None:
    ranks = [h.rank for h in hypotheses]
    if ranks != list(range(1, len(ranks) + 1)):
        raise ValueError(f"hypothesis ranks must be 1..n in order, got {ranks}")
