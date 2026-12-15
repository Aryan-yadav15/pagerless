# INCIDENTS.md — Bugs, Breakages & Lessons

> Every time something breaks in a non-trivial way (provider died, API changed, wrong diagnosis shipped, crash, bad AI output, a fix that took > 30 min), log it here.
> Goal: **never solve the same problem twice.** Claude Code must read the "Lessons" section before touching an area listed there.
> Note: these are incidents in *building pagerless*, not the lab's simulated incidents (those live in `bench/`).

---

## Lessons (read first — distilled rules from past incidents)
| Area | Rule learned | From incident |
|---|---|---|
| | | |

---

## Open Incidents
| ID | Date | Title | Severity | Area | Owner |
|---|---|---|---|---|---|

Severity: **S1** wrong critical output / security issue / agent changed a system · **S2** feature broken · **S3** degraded / workaround exists · **S4** cosmetic

---

## Incident Log (newest first)

_None yet._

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
