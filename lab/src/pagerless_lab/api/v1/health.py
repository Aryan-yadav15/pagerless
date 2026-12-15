"""Liveness (`/health`) and readiness (`/ready`).

Readiness will also check Postgres and Redis once they exist (Phase 2).
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from pagerless_lab.api.deps import get_container
from pagerless_lab.api.envelope import Envelope
from pagerless_lab.container import Container

router = APIRouter(tags=["health"])


class HealthStatus(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: Literal["ok"]
    version: str


@router.get("/health")
async def health(container: Annotated[Container, Depends(get_container)]) -> Envelope[HealthStatus]:
    return Envelope.ok(HealthStatus(status="ok", version=container.settings.service_version))


@router.get("/ready")
async def ready(container: Annotated[Container, Depends(get_container)]) -> Envelope[HealthStatus]:
    return Envelope.ok(HealthStatus(status="ok", version=container.settings.service_version))
