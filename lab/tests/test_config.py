from pathlib import Path

import pytest

from pagerless_lab.core.config import load_settings
from pagerless_lab.core.errors import ConfigError
from pagerless_lab.main import create_app


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    for name in ("LAB_ENV", "LAB_SERVICE_VERSION", "LAB_LOG_LEVEL"):
        monkeypatch.delenv(name, raising=False)


def test_startup_fails_fast_naming_missing_variables() -> None:
    with pytest.raises(ConfigError, match=r"LAB_ENV.*LAB_SERVICE_VERSION"):
        create_app()


def test_settings_load_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LAB_ENV", "local")
    monkeypatch.setenv("LAB_SERVICE_VERSION", "deadbeef")

    settings = load_settings()

    assert settings.env == "local"
    assert settings.service_version == "deadbeef"


def test_invalid_environment_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LAB_ENV", "prod")
    monkeypatch.setenv("LAB_SERVICE_VERSION", "deadbeef")

    with pytest.raises(ConfigError, match="LAB_ENV"):
        load_settings()
