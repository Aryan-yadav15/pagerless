"""The `pagerless` command line. Thin: parse arguments, call a use case, render, exit."""

import asyncio
from enum import IntEnum
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from pagerless.application.agents.infra.agent import PROMPT_ID as INFRA_PROMPT_ID
from pagerless.application.agents.infra.agent import infra_agent
from pagerless.container import Container, build_container
from pagerless.core.config import load_settings
from pagerless.core.errors import (
    AllProvidersFailed,
    AppError,
    ConfigError,
    InvalidInput,
    NotFound,
)
from pagerless.core.logging import configure_logging
from pagerless.core.result import Err
from pagerless.domain.evidence import EvidenceBundle
from pagerless.domain.findings import FindingStatus

SERVICE_NAME = "pagerless"

app = typer.Typer(name=SERVICE_NAME, help="A read-only, multi-agent AI SRE.", no_args_is_help=True)
spike_app = typer.Typer(help="Phase 1 spike: run one agent over a recorded bundle.")
app.add_typer(spike_app, name="spike")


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
    container = _start()
    typer.echo(f"✓ config ok (env={container.settings.env})")


@spike_app.command("infra")
def spike_infra(
    bundle: Annotated[Path, typer.Option(help="EvidenceBundle JSON file.")],
    runs: Annotated[int, typer.Option(min=1, max=10, help="Sequential runs, to see spread.")] = 1,
) -> None:
    """Run the infra agent over a bundle and print the finding, latency and usage."""
    container = _start()
    evidence = _load_bundle(bundle)
    prompt = container.prompts[INFRA_PROMPT_ID]
    code = ExitCode.OK
    for run in range(1, runs + 1):
        result = asyncio.run(infra_agent(evidence, container.llm, prompt))
        if isinstance(result, Err):
            typer.echo(f"✗ run {run}: {_describe(result.error)}", err=True)
            code = max(code, _exit_code(result.error))
            continue
        meta = " ".join(f"{k}={v}" for k, v in sorted(result.meta.items()))
        typer.echo(f"run {run}: {meta}")
        typer.echo(result.value.model_dump_json(indent=2))
        if result.value.status is FindingStatus.INCONCLUSIVE:
            code = max(code, ExitCode.INCONCLUSIVE)
    raise typer.Exit(code)


def _start() -> Container:
    try:
        settings = load_settings()
        configure_logging(settings.log_level, SERVICE_NAME, package_version(SERVICE_NAME))
        return build_container(settings)
    except ConfigError as exc:
        typer.echo(f"✗ {exc}", err=True)
        raise typer.Exit(ExitCode.USAGE) from exc


def _load_bundle(path: Path) -> EvidenceBundle:
    try:
        return EvidenceBundle.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as exc:
        typer.echo(f"✗ cannot load bundle {path}: {exc}", err=True)
        raise typer.Exit(ExitCode.USAGE) from exc


def _describe(error: AppError) -> str:
    """One line per failure; for "all providers failed", each provider's own reason."""
    line = f"{error.code}: {error.message}"
    if isinstance(error, AllProvidersFailed):
        line += "".join(f"\n    - {cause.code}: {cause.message}" for cause in error.causes)
    return line


def _exit_code(error: AppError) -> ExitCode:
    """The one place error types become exit codes (CLAUDE.md §7)."""
    if isinstance(error, InvalidInput | NotFound):
        return ExitCode.USAGE
    return ExitCode.PROVIDER_FAILURE


def main() -> None:
    app()
