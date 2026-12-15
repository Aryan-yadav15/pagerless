"""The `pagerless` command line. Thin: parse arguments, call a use case, render, exit."""

from enum import IntEnum
from importlib.metadata import version as package_version

import typer

from pagerless.container import build_container
from pagerless.core.config import load_settings
from pagerless.core.errors import ConfigError
from pagerless.core.logging import configure_logging

SERVICE_NAME = "pagerless"

app = typer.Typer(name=SERVICE_NAME, help="A read-only, multi-agent AI SRE.", no_args_is_help=True)


class ExitCode(IntEnum):
    OK = 0
    INCONCLUSIVE = 1
    USAGE = 2
    PROVIDER_FAILURE = 3


@app.command()
def version() -> None:
    """Print the installed pagerless version."""
    typer.echo(package_version(SERVICE_NAME))


@app.command()
def doctor() -> None:
    """Check that configuration loads and the agent can start."""
    try:
        settings = load_settings()
    except ConfigError as exc:
        typer.echo(f"✗ {exc}", err=True)
        raise typer.Exit(ExitCode.USAGE) from exc

    configure_logging(settings.log_level, SERVICE_NAME, package_version(SERVICE_NAME))
    container = build_container(settings)
    typer.echo(f"✓ config ok (env={container.settings.env})")


def main() -> None:
    app()
