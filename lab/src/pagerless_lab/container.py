"""Composition root: the only place that builds clients, repositories and services."""

from dataclasses import dataclass

from pagerless_lab.core.clock import Clock, SystemClock
from pagerless_lab.core.config import LabSettings


@dataclass(frozen=True, slots=True)
class Container:
    settings: LabSettings
    clock: Clock


def build_container(settings: LabSettings) -> Container:
    return Container(settings=settings, clock=SystemClock())
