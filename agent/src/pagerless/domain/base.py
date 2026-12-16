"""Shared base and constrained types for every domain model.

Size limits live here because evidence and model output are untrusted (CLAUDE.md §16):
a runaway log line or an over-long model answer is rejected at the boundary, not deep inside.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

type ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
type LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
type EvidenceId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,63}$")]
type CommitSha = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{7,40}$")]
type Confidence = Annotated[float, Field(ge=0.0, le=1.0)]
type Count = Annotated[int, Field(ge=0)]
type DurationMs = Annotated[int, Field(ge=0)]


class DomainModel(BaseModel):
    """Immutable and strict: unknown fields are an error, so schema drift fails loudly."""

    model_config = ConfigDict(frozen=True, extra="forbid")
