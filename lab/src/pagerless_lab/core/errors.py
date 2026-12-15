"""Typed errors returned inside `Err` (CLAUDE.md section 7). Never raised across layers."""

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class AppError:
    """Base for every expected failure. `code` is stable and safe to show to API clients."""

    code: ClassVar[str] = "internal"
    message: str


@dataclass(frozen=True, slots=True)
class InvalidInput(AppError):
    code: ClassVar[str] = "invalid_input"


@dataclass(frozen=True, slots=True)
class NotFound(AppError):
    code: ClassVar[str] = "not_found"


@dataclass(frozen=True, slots=True)
class Conflict(AppError):
    code: ClassVar[str] = "conflict"


@dataclass(frozen=True, slots=True)
class Timeout(AppError):
    code: ClassVar[str] = "timeout"


@dataclass(frozen=True, slots=True)
class ProviderError(AppError):
    code: ClassVar[str] = "provider_error"
    provider: str


class ConfigError(Exception):
    """Raised once at startup when required settings are missing or invalid (fail fast)."""
