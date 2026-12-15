from importlib.metadata import version
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pagerless.entrypoints.cli import ExitCode, app

runner = CliRunner()


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("PAGERLESS_ENV", "PAGERLESS_LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


def test_version_prints_package_version() -> None:
    result = runner.invoke(app, ["version"])

    assert result.exit_code == ExitCode.OK
    assert result.output.strip() == version("pagerless")


def test_doctor_fails_fast_naming_missing_variable() -> None:
    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == ExitCode.USAGE
    assert "PAGERLESS_ENV" in result.output


def test_doctor_passes_with_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PAGERLESS_ENV", "test")

    result = runner.invoke(app, ["doctor"])

    assert result.exit_code == ExitCode.OK
    assert "env=test" in result.output
