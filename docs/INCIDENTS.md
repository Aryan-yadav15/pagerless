# INCIDENTS.md — Bugs, Breakages & Lessons

> Every time something breaks in a non-trivial way (provider died, API changed, wrong diagnosis shipped, crash, bad AI output, a fix that took > 30 min), log it here.
> Goal: **never solve the same problem twice.** Claude Code must read the "Lessons" section before touching an area listed there.
> Note: these are incidents in *building pagerless*, not the lab's simulated incidents (those live in `bench/`).

---

## Lessons (read first — distilled rules from past incidents)
| Area | Rule learned | From incident |
|---|---|---|
| tests / subprocess | Never wait a fixed time for a child process to start; wait on a signal it writes (a file, a pipe), so `make check` load can't make it flaky | INC-0001 |
| workflow | Gate commits on `make check`'s exit code (`make check && git commit`), never on a filtered or grepped copy of its output | INC-0001 |
| agents / prompting | Hide evidence from an agent by leaving the field out of its input model, never by sending it empty: to a model, `[]` means "none found" | INC-0002 |

---

## Open Incidents
| ID | Date | Title | Severity | Area | Owner |
|---|---|---|---|---|---|

Severity: **S1** wrong critical output / security issue / agent changed a system · **S2** feature broken · **S3** degraded / workaround exists · **S4** cosmetic

---

## Incident Log (newest first)

### INC-0002 — Infra agent's prompt sent hidden evidence as empty lists
- **Date / detected by:** 2026-12-17 · owner (Aryan Yadav), in design review of `infra_view`
- **Severity:** S3
- **Area:** agent / prompting · `agent/src/pagerless/application/agents/infra/agent.py`
- **Symptom:** the infra agent's rendered prompt contained `"log_patterns": []`, `"stack_traces": []` and `"changes": []`, although the bundle had one item of each.
- **Impact:** no wrong finding observed (spike 3/3 correct), and nothing was ever shipped to users. The risk: a model reads `[]` as "nothing found" and states facts it was never shown, e.g. "no errors in the logs", inside `suspected_cause`, where the citation check can't catch it.
- **Root cause (5 whys):**
  1. Why were the keys in the prompt? `infra_view` returned a full `EvidenceBundle` with three fields emptied.
  2. Why emptied? `model_copy(update=...)` can only replace values. Pydantic models can't drop fields.
  3. Why a full `EvidenceBundle`? Reusing one type made `render_evidence` and `evidence_ids` work with no new code, which was the cheapest path for a one-agent spike.
  4. Why wasn't the cost seen? The design was checked as types (does it validate, does the citation check narrow), not as what the model reads.
  5. Why did tests pass? They asserted that hidden *ids* were absent from the prompt, not hidden *keys*.
- **Fix:** `InfraEvidence`, a per-agent input model with only the visible fields; `infra_view` builds it. Owner's decision, recorded in [ADR 0007](adr/0007-per-agent-evidence-models.md). Regression test `test_prompt_omits_other_evidence_kinds_instead_of_sending_them_empty`.
- **Prevention:** Lessons row above; ADR 0007 applies to every future specialist.
- **Status:** Resolved
- **Time to resolve:** ~1 h, including discussing the options

### INC-0001 — Flaky process-kill test committed red
- **Date / detected by:** 2026-12-16 · test (`make check` output)
- **Severity:** S4
- **Area:** build/CI · `agent/tests/integrations/llm/test_claude_code_provider.py`
- **Symptom:** `test_cancelled_call_kills_the_process` failed with `FileNotFoundError` on the pid file during the full `make check`, but passed when run alone.
- **Impact:** one local commit contained a failing test for a few minutes; it was amended before any push.
- **Root cause:** the test cancelled after a fixed 0.5 s. Under the load of the full check, the stub `claude` script hadn't started yet. The commit went through because the command chained `git commit` after a `grep` of the check output, so the grep's exit code was used, not `make check`'s.
- **Fix:** the stub writes its pid atomically; the test waits for the pid file, then cancels. Ran 5× in a row green. Commit amended (now `fe89789`).
- **Prevention:** two Lessons rows above.
- **Status:** Resolved
- **Time to resolve:** ~5 min

<!-- Template:
### INC-0001 — <short title>
- **Date / detected by:** YYYY-MM-DD · <me | test | monitoring | user>
- **Severity:** S1 / S2 / S3 / S4
- **Area:** <module | gateway:provider | agent | lab | infra | build/CI>
- **Symptom:** what was seen
- **Impact:** what/who was affected, for how long
- **Root cause:** the real why (5-whys if needed)
- **Fix:** what changed (commit / PR link)
- **Prevention:** test added, alert added, rule added to CLAUDE.md / Lessons
- **Status:** Open · Mitigated · Resolved
- **Time to resolve:**
-->

---

## Recurring Watch-list
Fragile external dependencies to re-check when something feels off:
- `claude -p` CLI flags and JSON output format (changes with Claude Code releases); plan usage limits for automated runs
- LangGraph API changes between minor versions
- Drain3: last release 2022 — check it still installs on the pinned Python
- Grafana / Loki / Tempo config formats across major versions
- AWS free-tier and credit expiry (owner's account)
