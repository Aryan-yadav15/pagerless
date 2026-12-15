"""App factory. Importing this module has no side effects.

Run with `uvicorn --factory pagerless_lab.main:create_app`.
"""

from fastapi import FastAPI

from pagerless_lab.api import middleware
from pagerless_lab.api.v1 import health
from pagerless_lab.container import build_container
from pagerless_lab.core.config import LabSettings, load_settings
from pagerless_lab.core.logging import configure_logging

SERVICE_NAME = "pagerless-lab"


def create_app(settings: LabSettings | None = None) -> FastAPI:
    resolved = settings or load_settings()
    configure_logging(resolved.log_level, SERVICE_NAME, resolved.service_version)

    app = FastAPI(title=SERVICE_NAME, version=resolved.service_version)
    app.state.container = build_container(resolved)
    middleware.install(app)
    app.include_router(health.router)
    return app
