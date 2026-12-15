"""Agent settings from `PAGERLESS_*` environment variables. Startup fails fast on missing values."""

from typing import Literal

from pydantic import ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from pagerless.core.errors import ConfigError

type Environment = Literal["local", "aws", "test"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PAGERLESS_", frozen=True, extra="ignore")

    env: Environment
    log_level: LogLevel = "INFO"


def load_settings() -> AgentSettings:
    """Read settings once at startup; name every missing variable instead of failing later."""
    try:
        return AgentSettings()  # values come from PAGERLESS_* environment variables
    except ValidationError as exc:
        names = ", ".join(f"PAGERLESS_{'.'.join(map(str, e['loc'])).upper()}" for e in exc.errors())
        raise ConfigError(f"Missing or invalid settings: {names}. See .env.example.") from exc
