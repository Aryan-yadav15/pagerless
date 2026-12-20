# PROGRESS.md — pagerless Build Log

> Living status of the build. Claude Code updates this **at the end of every working session** and whenever a task changes state.
> Source of truth for "where are we?". Plan lives in `docs/PLAN.md`; rules in `CLAUDE.md`.

---

## Current Snapshot
- **Phase:** 1 — LLM spike ✅ done; next is Phase 2 — local lab + `cache-down`
- **Current focus:** — (LLM layer now has Claude Code, Gemini and OpenAI-compatible/AICredits providers)
- **Next up:** Phase 2, task 1: plan the lab app (FastAPI + Redis + Postgres + worker) and its Compose stack
- **Blocked on:** —
- **Last updated:** 2026-12-20 by claude

---

## Phase Tracker
| Phase | Status | Started | Done | Notes |
|---|---|---|---|---|
| 0. Setup | ✅ Done | 2026-12-15 | 2026-12-15 | Skeleton, rules, CI, ADRs 0001–0005 |
| 1. LLM spike | ✅ Done | 2026-12-16 | 2026-12-16 | 3/3 correct and valid, ~11.3 s per call; terms: individual use OK, never as a service ([0006](adr/0006-locked-down-claude-p-invocation.md)) |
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
| `LlmGateway` | config order: `ClaudeCodeLlmProvider` (default) · `GeminiLlmProvider` (opt-in, API key) · `OpenAiCompatibleLlmProvider` (opt-in, API key; AICredits by default) · `FakeLlmProvider` (tests/offline only) | ✅ schema validation + 1 retry, timeout, breaker, concurrency cap; contract suite |

### Agents
| Agent | Status | Flag | Notes |
|---|---|---|---|
| `infra_agent` | ✅ spike | none yet (only `pagerless spike infra` runs it); flag lands with the graph | Sees `InfraEvidence` (metrics only, ADR 0007); prompt `infra_agent.v1`; golden test on `cache_down.json` |

### Chaos scenarios
| Scenario | Status | Expected diagnosis in `bench/scenarios.yaml` |
|---|---|---|
| — | | |

### Entrypoints & endpoints
| Item | Status | Notes |
|---|---|---|
| lab `GET /health`, `GET /ready` | ✅ | Envelope + version; readiness checks deps from Phase 2 |
| `pagerless version`, `pagerless doctor` | ✅ | CLI exit codes: 0 ok, 1 inconclusive, 2 usage, 3 provider failure |
| `pagerless spike infra --bundle <file> [--runs N]` | ✅ | Phase 1 measurement tool |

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
| 2026-12-16 | Format check (schema) in the gateway with 1 retry; meaning check (citations) in the agent | Gateway can't know the bundle; agent can't fix JSON uniformly | — |
| 2026-12-16 | Full PLAN §6 domain model now, not minimal | Owner's call: stable contracts early; schemas are generated so drift is visible | — |
| 2026-12-16 | Fake LLM is never a production fallback | An outage must not become a confident fake diagnosis | — |
| 2026-12-16 | Locked-down `claude -p` flags; spike results | No user hooks/MCP/CLAUDE.md/tools; ~4× faster | [0006](adr/0006-locked-down-claude-p-invocation.md) |
| 2026-12-16 | Repo public on GitHub; no Claude co-author trailers | Owner's call | — |
| 2026-12-16 | LLM settings from env for now, YAML later | Avoid adding pyyaml until `agents.yaml` (Phase 4) needs it | — |
| 2026-12-17 | Per-agent evidence models; hidden kinds absent, not empty (owner's catch and decision) | `[]` reads as "none found" to a model; see and cite come from one object | [0007](adr/0007-per-agent-evidence-models.md) |
| 2026-12-17 | Gemini API provider (opt-in); JSON mode only, schema stays in the prompt | Owner wants to test whether a light model can do the job; native schema dialect not verified | — |
| 2026-12-17 | LLM adapters per wire format; AICredits through `OpenAiCompatibleLlmProvider`, no `models` fallback list (owner's decision) | One adapter covers AICredits, OpenAI, Ollama; logs name the model that really answered | [0008](adr/0008-adapt-llm-providers-by-wire-format.md) |
| 2026-12-17 | Phase 4 first update (~30 s) comes from plain code: the earliest metric to change, worded as a provisional symptom, never a cause; says so when there's no clear signal (owner's decision) | Works on unseen incidents (no closed list), free, instant, can't hallucinate; the brief gives the conclusion. A decision model (e.g. TypeSafe Jev) above a probability threshold is a later option if the benchmark shows it helps | — |

---

## Session Log (newest first)

### 2026-12-17 → 2026-12-20 — Per-agent evidence, two API-key LLM providers, Phase 4 first-update design
- **Goal:** fix how the infra agent's evidence is hidden; let the benchmark compare more models than `claude -p`; settle what the Phase 4 first update is.
- **Done:** `InfraEvidence` per-agent input model (ADR 0007, INC-0002) and the `EvidenceView` plan for Phase 4; `GeminiLlmProvider` + `GeminiMapper` (opt-in, JSON mode); shared `JsonHttpClient` (`providers/http.py`) and `_http_error` mapping; `OpenAiCompatibleLlmProvider` + `OpenAiCompatibleMapper` (Bearer auth, `json_object`, `max_completion_tokens`, no `models` list), AICredits by default (ADR 0008); real AICredits fixture recorded from `anthropic/claude-haiku-5.5`; container fails fast without the provider's API key; `httpx2` banned outside providers (and three named provider tests); README section and `.env.example` vars; Phase 4 first-update decision in the Decisions Log.
- **Model runs on `cache_down.json`:** Gemini 3.8 Flash 3/3 correct; Claude Sonnet 5.5 via AICredits 3/3 correct, 6.2–6.5 s, ≈₹2.95 per call (≈18× Haiku's price, which points to choosing a model per agent role for the bench).
- **Changed files / modules:** `agent/src/pagerless/{application/agents/infra, core/config.py, container.py, integrations/llm/{mappers.py, providers/gemini.py, providers/http.py, providers/openai_compatible.py}}`, `agent/tests/{integrations/llm, fixtures/gemini, fixtures/openai_compatible, test_container.py}`, `ruff.toml`, `.env.example`, `README.md`, ADRs 0003, 0007, 0008, INCIDENTS.
- **Tests:** 37 added (104 total), all passing; each of the three provider commits passes `make check` on its own. Not yet pushed (local `main` 3 ahead of `origin`), so CI hasn't run on them.
- **Open issues / follow-ups:** known issues #8 (currency on `LlmUsage`) and #9 (per-mapper transient retry) before the bench; `ruff.toml` per-file ignore for `test_openai_compatible_provider.py` awaits the owner's OK.
- **Next session should start with:** push `main` (owner's call), then Phase 2 planning (`/plan-feature` for the lab).

### 2026-12-16 — Phase 1: LLM spike
- **Goal:** build the LLM provider layer and one agent; measure `claude -p` latency, validity and terms.
- **Done:** full PLAN §6 domain models plus generated `schemas/*.json` with a drift test; `LlmGateway` (schema validation + 1 retry, timeout, circuit breaker, concurrency cap, provider fallback); `FakeLlmProvider`; `ClaudeCodeLlmProvider` + `ClaudeCodeMapper` (locked-down flags, recorded 2.1.311 envelope); contract suite over both providers; `infra_agent` + prompt `infra_agent.v1` + hand-written `cache_down.json` golden test; `pagerless spike infra`; ADR 0006; terms checked; repo published at github.com/Aryan-yadav15/pagerless (public), with Claude co-author trailers stripped from history.
- **Spike result:** 3/3 correct and valid on the first attempt, ~11.3 s and ~11.6k input tokens per call. `--setting-sources ""` cut a trivial call from ~6 s to ~1.4 s.
- **Changed files / modules:** `agent/src/pagerless/{domain, core/breaker.py, core/config.py, core/clock.py, integrations/llm, application, store/prompts.py, container.py, entrypoints/cli.py}`, `agent/prompts/`, `agent/tests/`, `schemas/`, `scripts/generate_schemas.py`, `.env.example`, `README.md`, ADRs 0005–0006.
- **Tests:** 55 added (67 total), all passing locally and in CI (first GitHub run: ci-agent, ci-lab and secrets all green).
- **Open issues / follow-ups:** known issues #3–#5; record the CLI version per investigation (Phase 4); infra flag lands with the graph.
- **Next session should start with:** Phase 2 planning (`/plan-feature` for the lab).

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
| 3 | ~11.6k input tokens per specialist call (indented metric JSON) | agent / prompting | Low | Compact rendering if latency or limits get tight |
| 4 | Logs print to stdout, mixed with CLI output | agent / core logging | Low | Route logs to stderr when the CLI grows |
| 5 | Injected text can push `confidence` to 1.0 (passes the 0–1 schema) | agent / lead | Medium | Phase 4: code caps confidence (e.g. by number of agreeing independent sources) |
| 6 | A large bundle can render past `LlmRequest.prompt`'s 400k-char limit; building the request then raises `ValidationError` instead of returning `Err` (CLAUDE.md §7) | agent / prompting | Medium | Phase 3, with real bundles: compact the rendering (#3) and return `Err(InvalidInput)` when it still doesn't fit |
| 7 | `render_evidence` takes any `DomainModel`, too broad for an evidence-only function | agent / prompting | Low | Phase 4: `EvidenceView` Protocol + shared citation check (ADR 0007 follow-up) |
| 8 | Gemini and OpenAI-compatible cost reported as 0 (Gemini sends no price; AICredits sends `usage.cost` in INR but `LlmUsage` has no currency) | agent / llm | Low | Before the bench reports cost: add a currency code to `LlmUsage` (CLAUDE.md §6), read AICredits' `usage.cost`, price table for Gemini |
| 9 | `LlmGateway` has no retry with backoff + jitter for transient provider errors (HTTP 503 "high demand", short 429s); it goes straight to the next provider (CLAUDE.md §9, §15) | agent / llm | Medium | Add before the bench runs: retry transient errors only, bounded by the call timeout. Each mapper decides what is transient: Google's 503 is an overload (retry), AICredits' 503 means no provider for the model (don't) (ADR 0008) |
