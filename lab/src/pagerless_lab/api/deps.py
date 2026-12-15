"""FastAPI dependencies: routes get what they need from the container, never build it."""

from typing import cast

from fastapi import Request

from pagerless_lab.container import Container


def get_container(request: Request) -> Container:
    return cast("Container", request.app.state.container)
