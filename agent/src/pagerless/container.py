"""Composition root: settings → providers → gateways → store → use cases.

The only module allowed to import `integrations/<domain>/providers/` (enforced by import-linter).
"""

from dataclasses import dataclass

from pagerless.core.clock import Clock, SystemClock
from pagerless.core.config import AgentSettings


@dataclass(frozen=True, slots=True)
class Container:
    settings: AgentSettings
    clock: Clock


def build_container(settings: AgentSettings) -> Container:
    return Container(settings=settings, clock=SystemClock())
