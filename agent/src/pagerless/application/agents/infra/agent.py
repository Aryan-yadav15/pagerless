"""`infra_agent`: metrics slice of the bundle in, `Finding` out.

Prompt: `prompts/infra_agent.v1.md` · output schema: `domain.findings.FindingDraft`.
"""

from pagerless.application.prompting import render_evidence
from pagerless.core.errors import SchemaViolation
from pagerless.core.result import Err, Ok, Result
from pagerless.domain.evidence import EvidenceBundle
from pagerless.domain.findings import AgentName, Finding, FindingDraft
from pagerless.domain.llm import LlmRequest, Prompt
from pagerless.integrations.llm.gateway import LlmGateway

PROMPT_ID = "infra_agent.v1"


def infra_view(bundle: EvidenceBundle) -> EvidenceBundle:
    """Only what this specialist should reason over; logs and changes belong to other agents."""
    return bundle.model_copy(update={"log_patterns": (), "stack_traces": (), "changes": ()})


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
