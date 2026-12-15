"""Lab settings from environment variables (prefix `LAB_`). Startup fails fast on missing values."""

from typing import Literal

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from pagerless_lab.core.errors import ConfigError

type Environment = Literal["local", "aws", "test"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class LabSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LAB_", frozen=True, extra="ignore")

    env: Environment
    # The git sha of the running build. Every log and span carries it so the agent can
    # match an incident to the exact code that was live.
    service_version: str = Field(min_length=1)
    log_level: LogLevel = "INFO"


def load_settings() -> LabSettings:
    """Read settings once at startup; name every missing variable instead of failing later."""
    try:
        return LabSettings()  # values come from LAB_* environment variables
    except ValidationError as exc:
        names = ", ".join(f"LAB_{'.'.join(map(str, e['loc'])).upper()}" for e in exc.errors())
        raise ConfigError(f"Missing or invalid settings: {names}. See .env.example.") from exc
