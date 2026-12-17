"""`infra_agent`: metrics slice of the bundle in, `Finding` out.

Prompt: `prompts/infra_agent.v1.md` · output schema: `domain.findings.FindingDraft`.
"""

from pydantic import Field

from pagerless.application.prompting import render_evidence
from pagerless.core.errors import SchemaViolation
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.alert import Alert
from pagerless.domain.base import CommitSha, DomainModel
from pagerless.domain.evidence import (
    MAX_ITEMS_PER_KIND,
    EvidenceBundle,
    EvidenceSource,
    MetricSeries,
    TimeWindow,
)
from pagerless.domain.findings import AgentName, Finding, FindingDraft
from pagerless.domain.llm import LlmRequest, Prompt
from pagerless.integrations.llm.gateway import LlmGateway

PROMPT_ID = "infra_agent.v1"


class InfraEvidence(DomainModel):
    """What the infra agent sees. Logs, traces and changes are absent, not empty: an empty list
    would read as "none found", and independent specialists need disjoint evidence.
    """

    alert: Alert
    window: TimeWindow
    live_commit: CommitSha | None
    metrics: tuple[MetricSeries, ...] = Field(default=(), max_length=MAX_ITEMS_PER_KIND)
    missing_sources: frozenset[EvidenceSource] = frozenset()

    @property
    def evidence_ids(self) -> frozenset[str]:
        return frozenset(m.id for m in self.metrics)


def infra_view(bundle: EvidenceBundle) -> InfraEvidence:
    return InfraEvidence(
        alert=bundle.alert,
        window=bundle.window,
        live_commit=bundle.live_commit,
        metrics=bundle.metrics,
        missing_sources=bundle.missing_sources,
    )


async def infra_agent(bundle: EvidenceBundle, llm: LlmGateway, prompt: Prompt) -> Result[Finding]:
    view = infra_view(bundle)
    request = LlmRequest(prompt_version=prompt.id, system=prompt.text, prompt=render_evidence(view))
    result = await llm.generate(request, FindingDraft)
    if isinstance(result, Err):
        return result

    unknown = result.value.cited_ids - view.evidence_ids
    if unknown:
        # Valid shape, wrong content: the model cited evidence that isn't in its view.
        message = f"{prompt.id} cited unknown evidence ids: {sorted(unknown)}"
        return Err(SchemaViolation(message=message))
    return Ok(Finding.from_draft(AgentName.INFRA, result.value), meta=result.meta)
