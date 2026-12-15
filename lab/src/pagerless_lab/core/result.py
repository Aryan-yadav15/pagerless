"""`Result` = `Ok | Err`: how services and repositories report outcomes without raising."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from pagerless_lab.core.errors import AppError


@dataclass(frozen=True, slots=True)
class Ok[T]:
    value: T
    meta: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Err:
    error: AppError


type Result[T] = Ok[T] | Err
