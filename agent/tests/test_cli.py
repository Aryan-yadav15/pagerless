import json
from importlib.metadata import version
from pathlib import Path

import pytest
from typer.testing import CliRunner

from pagerless.entrypoints.cli import ExitCode, app

runner = CliRunner()
TESTS = Path(__file__).resolve().parent
BUNDLE = TESTS / "bundles" / "cache_down.json"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("PAGERLESS_ENV", "PAGERLESS_LOG_LEVEL", "PAGERLESS_LLM__PROVIDERS"):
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


def _stub_claude(tmp_path: Path) -> Path:
    """A fake `claude` binary answering with the recorded cache-down finding."""
    envelope = json.loads((TESTS / "fixtures" / "claude_code" / "success.json").read_text())
    answer = (TESTS / "fixtures" / "llm" / "infra_agent.v1.cache_down.json").read_text()
    envelope["structured_output"] = json.loads(answer)
    (tmp_path / "envelope.json").write_text(json.dumps(envelope))
    script = tmp_path / "claude"
    script.write_text(f"#!/bin/sh\ncat > /dev/null\ncat '{tmp_path / 'envelope.json'}'\n")
    script.chmod(0o755)
    return script


def test_spike_infra_runs_the_agent_end_to_end(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PAGERLESS_ENV", "test")
    monkeypatch.setenv("PAGERLESS_LLM__CLAUDE_CODE__BINARY", str(_stub_claude(tmp_path)))

    result = runner.invoke(app, ["spike", "infra", "--bundle", str(BUNDLE)])

    assert result.exit_code == ExitCode.OK, result.output
    assert "provider=claude_code" in result.output
    assert '"agent": "infra_agent"' in result.output


def test_spike_infra_with_no_provider_answer_is_provider_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PAGERLESS_ENV", "test")
    monkeypatch.setenv("PAGERLESS_LLM__PROVIDERS", '["fake"]')

    result = runner.invoke(app, ["spike", "infra", "--bundle", str(BUNDLE)])

    assert result.exit_code == ExitCode.PROVIDER_FAILURE
    assert "all_providers_failed" in result.output


def test_spike_infra_with_bad_bundle_is_usage_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PAGERLESS_ENV", "test")
    bad = tmp_path / "bundle.json"
    bad.write_text("{}")

    result = runner.invoke(app, ["spike", "infra", "--bundle", str(bad)])

    assert result.exit_code == ExitCode.USAGE
