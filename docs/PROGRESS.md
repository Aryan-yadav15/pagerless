# PROGRESS.md — pagerless Build Log

> Living status of the build. Claude Code updates this **at the end of every working session** and whenever a task changes state.
> Source of truth for "where are we?". Plan lives in `docs/PLAN.md`; rules in `CLAUDE.md`.

---

## Current Snapshot
- **Phase:** 0 — Setup ✅ done; next is Phase 1 — LLM spike (see PLAN.md §10)
- **Current focus:** —
- **Next up:** `Finding`/`Brief` schemas, `LlmProvider` protocol + `LlmGateway`, `FakeLlmProvider`, `ClaudeCodeLlmProvider`; one infra agent over a hand-written `cache-down` bundle
- **Blocked on:** —
- **Last updated:** 2026-12-15 by claude

---

## Phase Tracker
| Phase | Status | Started | Done | Notes |
|---|---|---|---|---|
| 0. Setup | ✅ Done | 2026-12-15 | 2026-12-15 | Skeleton, rules, CI, ADRs 0001–0005 |
| 1. LLM spike | ⬜ Not started | | | Riskiest unknown: `claude -p` latency, validity, limits |
| 2. Local lab + `cache-down` | ⬜ Not started | | | |
| 3. Evidence collector | ⬜ Not started | | | |
| 4. Multi-agent investigation | ⬜ Not started | | | |
| 5. Code agent + `n-plus-one` | ⬜ Not started | | | |
| 6. Benchmark | ⬜ Not started | | | |
| 7. AWS mode | ⬜ Not started | | | Owner-led (`infra/`) |
| 8. Launch | ⬜ Not started | | | |

Status keys: ⬜ Not started · 🟦 In progress · 🟨 Blocked · ✅ Done

---

## Inventory (what exists)
### Gateways & Providers
| Gateway | Providers (priority order) | Status |
|---|---|---|
| — | — | None yet (Phase 1 adds `LlmGateway`) |

### Agents
| Agent | Status | Flag | Notes |
|---|---|---|---|
| — | | | |

### Chaos scenarios
| Scenario | Status | Expected diagnosis in `bench/scenarios.yaml` |
|---|---|---|
| — | | |

### Entrypoints & endpoints
| Item | Status | Notes |
|---|---|---|
| lab `GET /health`, `GET /ready` | ✅ | Envelope + version; readiness checks deps from Phase 2 |
| `pagerless version`, `pagerless doctor` | ✅ | CLI exit codes: 0 ok, 1 inconclusive, 2 usage, 3 provider failure |

---

## Decisions Log (short; big ones get an ADR)
| Date | Decision | Why | ADR |
|---|---|---|---|
| 2026-12-15 | Monorepo, two isolated parts, layered | Agent must see the lab only through telemetry | [0001](adr/0001-architecture-and-layering.md) |
| 2026-12-15 | Gateway/provider for every external source | Local vs AWS vs fake is just config | [0002](adr/0002-gateway-provider-pattern.md) |
| 2026-12-15 | Python 3.13, exact pins | LangGraph supports up to 3.13 | [0003](adr/0003-toolchain-versions.md) |
| 2026-12-15 | LangGraph graph runtime only | Fan-out/fan-in, routing, streaming; no LangChain wrappers | [0004](adr/0004-langgraph-for-orchestration.md) |
| 2026-12-15 | `claude -p` first LLM provider | Zero-setup for Claude Code users | [0005](adr/0005-claude-code-as-first-llm-provider.md) |
| 2026-12-15 | Notifications modular; console + Markdown first | Being notified matters, the channel doesn't | — |
| 2026-12-15 | No Kubernetes for now | Compose + ECS first | — |
| 2026-12-15 | Ruff N818 off | Typed errors are values in `Err`, not exceptions | — |

---

## Session Log (newest first)

### 2026-12-15 — Bootstrap skeleton
- **Goal:** turn the project plan into a structured, empty-but-working repo.
- **Done:** PLAN, root and per-part CLAUDE.md, INCIDENTS, ADRs 0001–0005; uv workspace (`pagerless-lab`, `pagerless`); core primitives (config with fail-fast, Result, typed errors, structlog JSON logging, Clock); lab `/health` + `/ready` with envelope and correlation id; agent CLI (`version`, `doctor`); ruff, strict mypy, 5 import-linter contracts, repo rules, pre-commit + gitleaks; CI per part + secret scan; `.claude/` commands, reviewers and hooks.
- **Changed files / modules:** everything (initial commit).
- **Tests:** 12 added, all passing. 14 throwaway violations each caught by `make check`.
- **Open issues / follow-ups:** CI not yet run on GitHub (repo not pushed); Docker image tags pinned in Phase 2.
- **Next session should start with:** Phase 1 task 1 (PLAN.md §16).

---

## Known Issues / Tech Debt
| # | Issue | Area | Severity | Plan |
|---|---|---|---|---|
| 1 | drain3 last released 2022 (declares Python 3.6–3.7) | agent / collector | Low | Verify in Phase 3; replace with a small grouper if it fails |
| 2 | `core/` duplicated in lab and agent (by design, ADR 0001) | both | Low | Revisit if they diverge |
