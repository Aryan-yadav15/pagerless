import pytest
from pydantic import SecretStr

from pagerless.container import build_container
from pagerless.core.config import (
    AgentSettings,
    GeminiSettings,
    LlmProviderName,
    LlmSettings,
    OpenAiCompatibleSettings,
)
from pagerless.core.errors import ConfigError


def _settings(gemini: GeminiSettings) -> AgentSettings:
    llm = LlmSettings(providers=(LlmProviderName.GEMINI,), gemini=gemini)
    return AgentSettings(env="test", llm=llm)


def test_gemini_without_key_fails_at_startup() -> None:
    with pytest.raises(ConfigError, match="PAGERLESS_LLM__GEMINI__API_KEY"):
        build_container(_settings(GeminiSettings(api_key=None)))


def test_gemini_with_key_builds() -> None:
    container = build_container(_settings(GeminiSettings(api_key=SecretStr("k"))))

    assert container.llm is not None


def test_openai_compatible_without_key_fails_at_startup() -> None:
    llm = LlmSettings(providers=(LlmProviderName.OPENAI_COMPATIBLE,))

    with pytest.raises(ConfigError, match="PAGERLESS_LLM__OPENAI_COMPATIBLE__API_KEY"):
        build_container(AgentSettings(env="test", llm=llm))


def test_openai_compatible_with_key_builds() -> None:
    llm = LlmSettings(
        providers=(LlmProviderName.OPENAI_COMPATIBLE,),
        openai_compatible=OpenAiCompatibleSettings(api_key=SecretStr("k")),
    )

    assert build_container(AgentSettings(env="test", llm=llm)).llm is not None
