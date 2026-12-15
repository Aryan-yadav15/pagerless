"""Typed errors returned inside `Err` (CLAUDE.md §7). Never raised across layers."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class AppError:
    """Base for every expected failure. `code` is stable; entrypoints map it to exit codes."""

    code: ClassVar[str] = "internal"
    message: str


@dataclass(frozen=True, slots=True)
class InvalidInput(AppError):
    code: ClassVar[str] = "invalid_input"


@dataclass(frozen=True, slots=True)
class NotFound(AppError):
    code: ClassVar[str] = "not_found"


@dataclass(frozen=True, slots=True)
class PermissionDenied(AppError):
    code: ClassVar[str] = "permission_denied"


@dataclass(frozen=True, slots=True)
class Conflict(AppError):
    code: ClassVar[str] = "conflict"


@dataclass(frozen=True, slots=True)
class RateLimited(AppError):
    code: ClassVar[str] = "rate_limited"


@dataclass(frozen=True, slots=True)
class Timeout(AppError):
    code: ClassVar[str] = "timeout"


@dataclass(frozen=True, slots=True)
class ProviderError(AppError):
    code: ClassVar[str] = "provider_error"
    provider: str


@dataclass(frozen=True, slots=True)
class AllProvidersFailed(AppError):
    code: ClassVar[str] = "all_providers_failed"
    domain: str
    causes: Sequence[AppError] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class SchemaViolation(AppError):
    """A model or provider returned data that doesn't match its schema, even after one retry."""

    code: ClassVar[str] = "schema_violation"


class ConfigError(Exception):
    """Raised once at startup when required settings are missing or invalid (fail fast)."""
