"""The single response shape for every lab endpoint: `{data, meta, error}` (CLAUDE.md §19)."""

from typing import Self

from pydantic import BaseModel, ConfigDict

from pagerless_lab.core.errors import AppError


class ErrorBody(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    message: str


class Envelope[T](BaseModel):
    model_config = ConfigDict(frozen=True)

    data: T | None = None
    meta: dict[str, str] = {}
    error: ErrorBody | None = None

    @classmethod
    def ok(cls, data: T, meta: dict[str, str] | None = None) -> Self:
        return cls(data=data, meta=meta or {})

    @classmethod
    def fail(cls, error: AppError) -> Self:
        return cls(error=ErrorBody(code=error.code, message=error.message))
