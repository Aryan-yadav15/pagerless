# 0007 — Each specialist gets its own evidence model, with unused kinds absent rather than empty

- **Status:** Accepted
- **Date:** 2026-12-17
- **Deciders:** owner (Aryan Yadav, @Aryan-yadav15). The owner found the problem in review and chose this option; Claude implemented it.

## Context
Each specialist reasons over only its own kind of evidence (PLAN §4). That keeps their opinions independent, so the lead agent's "three agents agree" means something. It also keeps red herrings and free-text log content away from the agents that don't need them, and keeps prompts small (about 11.6k input tokens per infra call, ADR 0006).

In Phase 1, `infra_view` built that slice as `bundle.model_copy(update={"log_patterns": (), "stack_traces": (), "changes": ()})`. It returned a full `EvidenceBundle` with three fields emptied. In review, the owner pointed out that the rendered prompt still contained `"log_patterns": []`, `"stack_traces": []` and `"changes": []`. To a model, an empty list reads as "collected, nothing found", not "not given to you". The model could then conclude "there are no errors in the logs", a fact made up from an absence. The prompt's line "other specialists read the logs" only partly counters this. The 3/3 spike result doesn't rule it out (INC-0002).

Pydantic can't remove fields from an instance: `model_copy(update=...)` only replaces values, so the keys stay. Checked on pydantic 2.x: `model_dump_json(include={"alert", "metric", "window"})` silently drops the misspelled `"metric"`, with no error.

## Decision
Each specialist defines its own frozen input model, next to the agent in `application/agents/<name>/`. That model holds only the fields the agent may see, and its own `evidence_ids`. The agent's view function builds it from the `EvidenceBundle`.

The first one is `InfraEvidence(alert, window, live_commit, metrics, missing_sources)` in `application/agents/infra/agent.py`. `EvidenceBundle` stays the collector's complete output in `domain/`, unchanged.

The prompt (`render_evidence(view)`) and the citation check (`cited_ids - view.evidence_ids`) both read the same view object. What the model sees and what it may cite therefore can't drift apart.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| Keep emptied fields (Phase 1) | No new code | `[]` reads as "none found"; the model can invent facts from an absence | The problem this ADR fixes |
| Make the bundle's fields optional (`None` = not given) | One type; `None` and `()` differ | Weakens the collector's contract; three ways to say "no logs" (`None`, `()`, `missing_sources`) for every consumer; `null` is still rendered unless `exclude_none` | Moves the ambiguity into the domain |
| Exclude fields when rendering (`include=` set) | No new class per agent | The include set and the allowed-citation set can drift; typos in field names fail silently; an exclude-list would leak new bundle fields to every agent | Relies on convention and tests; a type checker can enforce this instead |
| **Per-agent evidence model** | Absent fields can't render; typos fail at type-check and construction; see and cite come from one object | One small class per specialist | **Chosen** |

## Consequences
- Good: the model never sees keys for evidence it isn't given. Adding a field to `EvidenceBundle` exposes it to no agent until that agent's model adds it (an allowlist by construction). Regression test: `test_prompt_omits_other_evidence_kinds_instead_of_sending_them_empty`.
- Bad / trade-offs: the logs and change agents (Phase 4) each need their own model, with a similar `evidence_ids`.
- Follow-ups:
  - **Phase 4, when `LogsEvidence` lands:** add an `EvidenceView` Protocol in `application/prompting.py` (`evidence_ids: frozenset[str]` + `model_dump_json`). Type `render_evidence` and one shared citation-check helper with it, and have every agent call that helper. Use a Protocol, not a base class: each view computes `evidence_ids` from different fields, so the views share a shape but not code. The shared module also never imports an agent. If the views do turn out to share code, decide again in a new ADR.
  - Decide then whether each view should pass through all of `missing_sources` or only its own kinds (today the infra view passes all of them).

## Revisit when
The number of specialists grows enough that one class each becomes a burden, or LangGraph state typing offers a cleaner per-node projection.
