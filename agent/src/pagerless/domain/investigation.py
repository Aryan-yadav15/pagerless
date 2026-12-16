"""One investigation per alert fingerprint, as kept by the store."""

from enum import StrEnum

from pydantic import AwareDatetime, Field

from pagerless.domain.base import Count, DomainModel, ShortText
from pagerless.domain.findings import Timings


class InvestigationStatus(StrEnum):
    RECEIVED = "received"
    COLLECTING = "collecting"
    INVESTIGATING = "investigating"
    COMPLETED = "completed"
    FAILED = "failed"


class Cost(DomainModel):
    """Money in integer micro-units plus a currency code; never floats (CLAUDE.md §6)."""

    llm_calls: Count = 0
    input_tokens: Count = 0
    output_tokens: Count = 0
    amount_micros: Count = 0
    currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")


class Investigation(DomainModel):
    id: ShortText
    alert_fingerprint: ShortText
    status: InvestigationStatus
    created_at: AwareDatetime
    bundle_ref: ShortText | None = None
    brief_ref: ShortText | None = None
    timings: Timings = Timings()
    cost: Cost = Cost()
