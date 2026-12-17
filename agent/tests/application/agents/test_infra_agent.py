"""Golden test: recorded cache-down bundle + recorded model answer → expected finding."""

import json
from datetime import UTC, datetime
from pathlib import Path

from pagerless.application.agents.infra.agent import PROMPT_ID, infra_agent
from pagerless.core.clock import ManualClock
from pagerless.core.config import LlmSettings
from pagerless.core.errors import SchemaViolation
from pagerless.core.result import Err, Ok
from pagerless.domain.evidence import EvidenceBundle
from pagerless.domain.findings import AgentName, FindingStatus
from pagerless.domain.llm import Prompt
from pagerless.integrations.llm.gateway import LlmGateway
from pagerless.integrations.llm.providers.fake import FakeLlmProvider

TESTS = Path(__file__).resolve().parents[2]
BUNDLE = EvidenceBundle.model_validate_json((TESTS / "bundles" / "cache_down.json").read_text())
ANSWER = (TESTS / "fixtures" / "llm" / "infra_agent.v1.cache_down.json").read_text()
PROMPT = Prompt(id=PROMPT_ID, text="You are the infrastructure specialist.")


def _setup(answer: str) -> tuple[LlmGateway, FakeLlmProvider]:
    clock = ManualClock(datetime(2026, 12, 16, tzinfo=UTC))
    provider = FakeLlmProvider({PROMPT_ID: [answer]}, clock=clock)
    return LlmGateway([provider], LlmSettings(), clock), provider


async def test_cache_down_yields_suspected_redis_finding() -> None:
    llm, _ = _setup(ANSWER)

    result = await infra_agent(BUNDLE, llm, PROMPT)

    assert isinstance(result, Ok)
    assert result.value.agent is AgentName.INFRA
    assert result.value.status is FindingStatus.SUSPECTED
    assert {"m_redis_up", "m_cache_hit_ratio"} <= result.value.cited_ids


async def test_prompt_holds_only_the_infra_slice() -> None:
    llm, provider = _setup(ANSWER)

    await infra_agent(BUNDLE, llm, PROMPT)

    sent = provider.calls[0]
    assert sent.system == PROMPT.text
    assert "m_redis_up" in sent.prompt
    assert "l_redis_refused" not in sent.prompt
    assert "c_deploy_1a2b3c4" not in sent.prompt


async def test_prompt_omits_other_evidence_kinds_instead_of_sending_them_empty() -> None:
    llm, provider = _setup(ANSWER)

    await infra_agent(BUNDLE, llm, PROMPT)

    sent = provider.calls[0].prompt
    for key in ("log_patterns", "stack_traces", "changes"):
        assert f'"{key}"' not in sent


async def test_citing_evidence_outside_the_view_is_rejected() -> None:
    answer = json.loads(ANSWER)
    answer["evidence"].append({"evidence_id": "l_redis_refused", "observation": "refused"})
    llm, _ = _setup(json.dumps(answer))

    result = await infra_agent(BUNDLE, llm, PROMPT)

    assert isinstance(result, Err)
    assert isinstance(result.error, SchemaViolation)
    assert "l_redis_refused" in result.error.message


async def test_inconclusive_is_a_valid_answer() -> None:
    answer = '{"status": "inconclusive", "suspected_cause": null, "confidence": 0.2}'
    llm, _ = _setup(answer)

    result = await infra_agent(BUNDLE, llm, PROMPT)

    assert isinstance(result, Ok)
    assert result.value.status is FindingStatus.INCONCLUSIVE
