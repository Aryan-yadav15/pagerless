"""Agent settings from `PAGERLESS_*` environment variables. Startup fails fast on missing values."""

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from pagerless.core.errors import ConfigError

type Environment = Literal["local", "aws", "test"]
type LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class LlmProviderName(StrEnum):
    CLAUDE_CODE = "claude_code"
    GEMINI = "gemini"
    OPENAI_COMPATIBLE = "openai_compatible"
    FAKE = "fake"


class ClaudeCodeSettings(BaseModel):
    model_config = ConfigDict(frozen=True)

    binary: str = "claude"
    model: str | None = None  # None = the CLI's default model


class GeminiSettings(BaseModel):
    """`api_key` is optional here so other setups start without it; the container requires it
    when `gemini` is in the provider list."""

    model_config = ConfigDict(frozen=True)

    api_key: SecretStr | None = None
    model: str = "gemini-3.5-flash-lite"
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"


class OpenAiCompatibleSettings(BaseModel):
    """Any `/chat/completions` service. Defaults point at AICredits, the first one we use;
    `model` is the router's id (`provider/model`). The container requires `api_key` when
    `openai_compatible` is in the provider list."""

    model_config = ConfigDict(frozen=True)

    api_key: SecretStr | None = None
    model: str = "anthropic/claude-haiku-5.5"
    base_url: str = "https://api.aicredits.in/v1"
    max_output_tokens: int = Field(default=8192, ge=1)


class LlmSettings(BaseModel):
    """`providers` is the fallback order. Fake is never a production fallback: it would turn an
    outage into confident fake diagnoses. Use it explicitly for tests and offline demos."""

    model_config = ConfigDict(frozen=True)

    providers: tuple[LlmProviderName, ...] = Field(
        default=(LlmProviderName.CLAUDE_CODE,), min_length=1
    )
    timeout_s: float = Field(default=120.0, gt=0)
    max_concurrency: int = Field(default=3, ge=1)
    breaker_failures: int = Field(default=3, ge=1)
    breaker_reset_s: float = Field(default=60.0, gt=0)
    claude_code: ClaudeCodeSettings = ClaudeCodeSettings()
    gemini: GeminiSettings = GeminiSettings()
    openai_compatible: OpenAiCompatibleSettings = OpenAiCompatibleSettings()


class AgentSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PAGERLESS_", env_nested_delimiter="__", frozen=True, extra="ignore"
    )

    env: Environment
    log_level: LogLevel = "INFO"
    llm: LlmSettings = LlmSettings()


def load_settings() -> AgentSettings:
    """Read settings once at startup; name every missing variable instead of failing later."""
    try:
        return AgentSettings()  # values come from PAGERLESS_* environment variables
    except ValidationError as exc:
        names = ", ".join(
            f"PAGERLESS_{'__'.join(map(str, e['loc'])).upper()}" for e in exc.errors()
        )
        raise ConfigError(f"Missing or invalid settings: {names}. See .env.example.") from exc
