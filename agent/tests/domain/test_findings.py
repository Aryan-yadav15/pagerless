import pytest
from pydantic import ValidationError

from pagerless.domain.findings import (
    AgentName,
    Brief,
    BriefStatus,
    Citation,
    Finding,
    FindingStatus,
    Hypothesis,
)

CITATION = Citation(evidence_id="l1", observation="120 'connection refused' errors from redis")


def _hypothesis(rank: int) -> Hypothesis:
    return Hypothesis(rank=rank, cause="redis is down", evidence=(CITATION,), confidence=0.8)


def test_inconclusive_finding_needs_no_cause() -> None:
    finding = Finding(
        agent=AgentName.INFRA,
        status=FindingStatus.INCONCLUSIVE,
        suspected_cause=None,
        confidence=0.1,
    )

    assert finding.evidence == ()


def test_suspected_finding_needs_evidence() -> None:
    with pytest.raises(ValidationError, match="at least one citation"):
        Finding(
            agent=AgentName.INFRA,
            status=FindingStatus.SUSPECTED,
            suspected_cause="redis is down",
            confidence=0.9,
        )


def test_confidence_is_bounded() -> None:
    with pytest.raises(ValidationError):
        _hypothesis(1).model_validate(_hypothesis(1).model_dump() | {"confidence": 1.5})


def test_ranked_brief_needs_hypotheses() -> None:
    with pytest.raises(ValidationError, match="at least one hypothesis"):
        Brief(investigation_id="inv1", status=BriefStatus.RANKED)


def test_brief_ranks_must_be_consecutive() -> None:
    with pytest.raises(ValidationError, match=r"1\.\.n"):
        Brief(
            investigation_id="inv1",
            status=BriefStatus.RANKED,
            hypotheses=(_hypothesis(1), _hypothesis(3)),
        )


def test_inconclusive_brief_is_valid_without_hypotheses() -> None:
    brief = Brief(investigation_id="inv1", status=BriefStatus.INCONCLUSIVE)

    assert brief.hypotheses == ()
