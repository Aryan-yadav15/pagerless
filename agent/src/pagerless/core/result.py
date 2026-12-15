"""`Result` = `Ok | Err`: how use cases, gateways and agents report outcomes without raising."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from pagerless.core.errors import AppError


@dataclass(frozen=True, slots=True)
class Ok[T]:
    value: T
    # e.g. {"provider": "claude_code", "is_stale": "false"}: for logs, never for branching.
    meta: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Err:
    error: AppError


type Result[T] = Ok[T] | Err
