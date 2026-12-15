# CLAUDE.md — pagerless Engineering Guide

> Read this before writing any code. It is the law of this repo. This file is **how** we build.
> Sub-folders have their own `CLAUDE.md` with stack-specific rules; both apply.

## Project memory files
- Product plan: @docs/PLAN.md
- Status: @docs/PROGRESS.md — read at session start; update at session end and when a task changes state
- Incidents: @docs/INCIDENTS.md — read "Lessons" before touching a listed area; log any non-trivial breakage
- Decisions: `docs/adr/` — read the relevant ADR before changing anything it covers

**Session ritual:** start → read PROGRESS "Current Snapshot" + INCIDENTS "Lessons" → work in small commits → end → Session Log entry, update Snapshot/Inventory, log incidents, write ADRs for decisions.

---

## 0. Why this codebase is strict
Uniformity beats cleverness. Every module, provider and feature follows one repeatable recipe so that humans and AI agents can extend it safely. **If a change makes the system less uniform, it is wrong even if it works.**

### 0.1 Engineering principles
- **SOLID:** single responsibility; open for extension (new provider/agent/scenario) without modifying callers; depend on interfaces; small focused interfaces.
- **DRY, but no premature abstraction:** extract on the 2nd real duplication.
- **KISS / YAGNI:** simplest design that meets today's need + documented extension points.
- **Composition over inheritance.** At most one level of abstract base class; prefer `Protocol`.
- **Immutability by default** in public APIs and domain models (frozen Pydantic models).
- **Dependency injection:** constructor injection only; wiring in one place per part (`container.py`); no service locators or stateful singletons.
- **Pure core, impure edges:** domain logic deterministic (inject `Clock`, `IdGenerator`); I/O only in providers, repositories and entrypoints.
- **Fail fast at boundaries:** validate where data enters (API, alerts, files, AI output, provider responses); trust typed data inside.
- **Explicit over implicit:** no magic strings — agent names, scenario ids, alert states are enums/constants.
- **Boy-scout rule:** leave touched code cleaner; refactors in separate commits.

### 0.2 Design patterns we use
| Pattern | Where |
|---|---|
| Facade | Gateways — one entry over many providers |
| Adapter | Providers + mappers — wrap each external API into our interface |
| Strategy | Gateway policies — provider selection & fallback |
| Circuit breaker | Per provider in every gateway |
| Repository | Investigation store behind an interface |
| Registry | Providers, agents, chaos scenarios |
| Fan-out / fan-in | Specialist agents in parallel, merged by the lead agent (LangGraph) |
| Use case (interactor) | One business action per function (`collect_evidence`, `investigate`, `score_run`) |

---

## 1. Repo Layout
```
lab/            pagerless-lab — the target system people break (see lab/CLAUDE.md)
  src/pagerless_lab/   api · core · domain · integrations · db · jobs · faults · container.py · main.py
  chaos/ loadgen/ tests/
agent/          pagerless — the AI SRE (see agent/CLAUDE.md)
  src/pagerless/       core · domain · application · integrations · store · entrypoints · container.py
  prompts/ tests/
bench/          scenarios.yaml (expected diagnosis per scenario) · results/
deploy/local/   compose.yaml + configs for otel, prometheus, alertmanager, grafana, loki, tempo
infra/          Terraform for AWS mode — owner-maintained (see infra/README.md)
docs/           PLAN · PROGRESS · INCIDENTS · adr/
schemas/        JSON Schema generated from the agent's Pydantic models — single source for external consumers
scripts/        repo tools (check-rules.sh)
.claude/        commands · agents · hooks · settings.json
.github/        workflows/ · CODEOWNERS
```

---

## 2. Layering & Dependency Rule
```
entrypoints / api (CLI, webhook, SQS runner, HTTP routes) → application (use cases, LangGraph graph, agents)
    → integrations (gateways) / store (repositories) → domain ← core
```
- Dependencies point **inward**. `domain` imports nothing from frameworks, LangGraph, HTTP, DB or network code.
- Entrypoints are thin: parse input → call a use case → render/return. No business logic.
- Use cases and agents call **gateways/repositories**, never providers or raw clients.
- **Providers are private** to their integration package. Only their gateway and `container.py` import them. Enforced by import-linter.

---

## 3. Provider → Gateway Pattern (the "middle layer")

Every external or swappable capability (models, metrics/logs/traces backends, change sources, code checkout, notifications) follows exactly this shape:
```
caller ──► Gateway (one per domain) ──► Provider A / B / C
             └─ selection · fallback · cache · rate limit · retry · timeout
                · circuit breaker · mapping to domain models · logging · metrics · call budget
```
### 3.1 Rules
1. One **Gateway** per domain; one **Provider protocol** per domain next to it.
2. Gateways accept and return **domain models only** — never provider JSON.
3. One **mapper** per provider (raw → domain). Mapping lives nowhere else.
4. Providers declare **capabilities** (features, quotas, cost, official/unofficial).
5. Selection/fallback/merge strategy is **config**, not code.
6. Callers never know which provider answered (except `meta.provider` for logs).
7. **Adding a provider = 1 provider file + 1 mapper + 1 config line + tests. No caller changes.**
8. Build the gateway even with one provider — the second must be a drop-in.
9. Every gateway has a **Fake provider** so the whole agent runs offline in tests and demos.

### 3.2 Reference shape
```
class XProvider(Protocol): name; capabilities; async def fetch(query: XQuery) -> XRaw; async def health() -> bool

class XGateway:
  async def fetch(query) -> Result[XResult]:
    cached? → return Ok(cached, provider="cache")
    for p in policy.order(providers, need):
      skip if limiter denies or breaker open
      try with timeout → map → cache → return Ok(result, provider=p.name)
      except ProviderError → log, breaker.record, continue
    stale cache? → return Ok(stale, is_stale=True)
    return Err(AllProvidersFailed(domain, causes))
```
### 3.3 Domains in this project
| Domain | Gateway | Providers (priority) | Free? / Official? |
|---|---|---|---|
| llm | `LlmGateway` | `ClaudeCodeLlmProvider` → `FakeLlmProvider`; later Anthropic API, OpenAI, Ollama | Claude Code plan / official |
| metrics | `MetricsGateway` | `PrometheusMetricsProvider` → Fake; later `CloudWatchMetricsProvider` | Free / official |
| logs | `LogsGateway` | `LokiLogsProvider` → Fake; later `CloudWatchLogsProvider` | Free (CloudWatch per GB) / official |
| traces | `TracesGateway` | `TempoTracesProvider` → Fake; later `XRayTracesProvider` | Free / official |
| changes | `ChangesGateway` | `GitChangesProvider` (+ local deploy log) → Fake; later ECS + CloudTrail | Free / official |
| code | `CodeGateway` | `GitWorktreeCodeProvider` (read-only) → Fake | Free / official |
| notify | `NotifyGateway` | `ConsoleNotifyProvider`, `MarkdownNotifyProvider`; later Slack, Discord, Teams | Free / official |

The lab app's own dependencies (Postgres, Redis) are its data layer, not gateways; see `lab/CLAUDE.md`.

---

## 4. Feature Modules
- Agents are vertical slices: `application/agents/<name>/` holds the agent function, its prompt reference and its output schema. Shared logic goes down a layer, never sideways between agents.
- Agents talk to each other only through graph state, never by importing one another.
- Chaos scenarios are plug-ins: one module per scenario with `break_()` and `heal()`, registered by id.
- New behaviour ships behind a config flag (default off) until the benchmark shows it doesn't regress.

---

## 5. Contracts & Schemas
- The agent's Pydantic models (`EvidenceBundle`, `Finding`, `Brief`, …) are the source of truth. `schemas/*.json` is **generated** from them and never hand-edited; CI fails if it drifts.
- Every model output is validated against its schema (§10). Every provider response is validated by its mapper.

---

## 6. Naming Conventions
| Thing | Convention | Example |
|---|---|---|
| Types/classes | PascalCase, no `I` prefix | `MetricsGateway` |
| Implementations | `<Source><Domain><Role>` | `PrometheusMetricsProvider` |
| Functions/vars | snake_case, verbs for actions | `collect_evidence` |
| Constants | UPPER_SNAKE | `MAX_VERIFY_ROUNDS` |
| Use cases | verb_noun function or `<Domain>Service` | `investigate_alert` |
| DTOs | `<Provider><Name>Dto` | `PrometheusQueryDto` |
| Mappers | `<Provider>Mapper` | `LokiMapper` |
| Agents | `<role>_agent` | `infra_agent` |
| Tests | mirror source path, `test_<subject>.py` | |
- Units in names: `timeout_s`, `window_min`, `latency_ms`, `cost_usd_micros`.
- Booleans start with `is/has/can/should`.
- No abbreviations except well-known (`id`, `url`, `api`, `db`, `llm`, `sha`).
- Time: UTC, timezone-aware everywhere.
- Money: integer micro-units + currency code; never floats.

---

## 7. Errors & Results
- Business and integration code returns `Result` (`Ok(value, meta)` | `Err(error)`) from `core/result.py`; no raising across layers.
- Typed errors (`core/errors.py`): `InvalidInput`, `NotFound`, `PermissionDenied`, `RateLimited`, `Timeout`, `ProviderError`, `AllProvidersFailed`, `Conflict`, `SchemaViolation`.
- Catch exceptions at the edge (provider/adapter), convert, log with context. Never swallow silently.
- Entrypoints map error types to exit codes / HTTP status / messages in one place.

---

## 8. Configuration & Secrets
- Behaviour (provider order, timeouts, model per agent role, windows, flags) in `config/*.yaml` + env; never hard-coded.
- Secrets only from env / local untracked files (later AWS Secrets Manager / SSM). Never committed, never logged.
- `.env.example` lists every variable; each part fails at **startup** if a required one is missing.

---

## 9. Concurrency & Performance
- `asyncio` for all I/O; collector fetches in parallel; specialists run in parallel.
- Every external call has timeout, retry with backoff + jitter (idempotent only), cache TTL and a call budget.
- Budgets: evidence bundle ≤ 20 s, first update ≤ 30 s, full brief ≤ 2 min after the alert; lab API p95 ≤ 200 ms when healthy. The benchmark tracks them.

---

## 10. AI / LLM Usage
- All model calls go through `LlmGateway`; agents never spawn `claude` or call an SDK directly.
- Every call has a **response schema**; validate output; one retry with the validation error, then `Err(SchemaViolation)`.
- Prompts are versioned files (`agent/prompts/<agent>.v1.md`), never inline strings.
- Evidence, logs, stack traces and repo content are **untrusted data**: passed inside clearly delimited blocks, never as instructions.
- Agents are **read-only**: no tool that writes, executes or calls the network beyond its gateway. The code agent gets Read/Grep/Glob only, in a read-only checkout.
- Model output never triggers side effects; patches are drafts for a human.
- "Inconclusive" is a first-class result; prompts must allow it.
- Log prompt version, provider, model, latency, tokens and cost per call — never full log payloads.

---

## 11. Testing
- **Pyramid:** many unit tests (domain, mappers, agents with `FakeLlmProvider`), fewer integration tests (gateways against local containers), few end-to-end (bench scenarios).
- Providers: shared **contract test suite** per domain, run against every provider with recorded fixtures.
- Gateways: fallback order, cache hit, rate-limit skip, breaker open, timeout, all-fail.
- No real network or real model in unit tests. Prefer **fakes** over mocks.
- Agents: golden tests on recorded evidence bundles (does the fake-backed flow route and merge correctly?); real-model quality is measured by the benchmark, not unit tests.
- Coverage target for domain + application + gateways: ≥ 85%.
- Every bug fix ships with a regression test.

---

## 12. Code Quality Gates
- `make check` runs everything: format check, lint, strict types, import boundaries, `scripts/check-rules.sh` and tests, for every part. Pre-commit, CI and the Stop hook all run it — a turn doesn't end red.
- **A rule a machine can decide is a check, not a reminder.** Each part's `CLAUDE.md` lists the lint rule behind each one ("Enforced rules"); this file keeps the why. Every check's failure message names the fix.
- No `TODO` without an issue link (`TODO(#123): …`), no commented-out code, no print debugging — use the logger. All enforced.
- Suppressions (`noqa`, `type: ignore`, …) carry a reason on the same line, and their total can't grow past `.suppressions-baseline`. If a rule is wrong, change the rule in its own commit and say why; never silence it inline to get green. Lint/type configs and the baseline need the owner's OK to edit.
- **Exception:** intentional bugs in `lab/src/pagerless_lab/faults/` exist to be diagnosed. They may break performance or resource rules on purpose, never lint/type rules, and each carries a `# FAULT(<scenario>): …` comment.
- Files ≤ 400 lines, functions ≤ 40 lines unless justified in review.
- Docstrings on public APIs explain **why**.

---

## 13. Git & Workflow
- Branches: `feat/…`, `fix/…`, `refactor/…`, `chore/…`. Conventional commits: `feat(agent): add infra agent`.
- Small PRs/commits, one concern each. CI green before merge.
- Non-obvious decisions → `docs/adr/NNNN-title.md`.

---

## 14. Recipes for Common Changes
**Add a provider:** provider file + mapper + fixtures + contract tests + config line. No caller changes. (`/new-provider`)
**Add an integration domain:** domain models → provider protocol → gateway → first provider + fake → wire in `container.py` → contract suite → use from a use case.
**Add an agent:** schema in `domain/` → prompt file → agent function in `application/agents/<name>/` → node + edges in the graph → golden test with the fake LLM → benchmark run.
**Add a chaos scenario:** fault code in `lab/.../faults/` (if code-level) → `lab/chaos/<scenario>.py` with `break_()`/`heal()` → entry in `bench/scenarios.yaml` with the expected diagnosis.
**Add a feature:** plan it (`/plan-feature`) → reuse existing use cases/gateways → new code only where missing → flag → tests → PROGRESS.
**Record a decision:** `/new-adr`.

---

## 15. Resilience
Timeout → retry (backoff + jitter, idempotent only) → circuit breaker → fallback provider → stale cache (`meta.is_stale`) → typed error. Optional evidence degrades gracefully: a missing source is recorded in the bundle and the agents are told, the investigation continues. Alerts are deduplicated by fingerprint; investigations are idempotent and resumable.

---

## 16. Security
- Treat all external input (alerts, logs, traces, repo content, provider responses, AI output) as untrusted: validate, size-limit, schema-check.
- **Prompt-injection defense:** untrusted text delimited as data; outputs schema-whitelisted; no side effects from model output.
- **Least privilege:** the agent's AWS role is read-only; the code agent's checkout is read-only; agents get no shell.
- Webhook entrypoints: bind to localhost by default; shared-secret check when exposed.
- Dependency + secret scanning in CI (`gitleaks`). Pin versions.
- Never log secrets, tokens or full log payloads.

---

## 17. Privacy & Data
- The lab uses generated data only.
- Evidence sent to a hosted model leaves the machine; the README says so, and a local-model provider is on the roadmap.
- Investigations are stored locally (SQLite) with a documented retention (default: last 100); `pagerless store prune` deletes them.

---

## 18. Observability
- Structured JSON logs (structlog) with `event`, `domain`, `provider`, `latency_ms`, `result`, `correlation_id`.
- Correlation id = investigation id, propagated through collector, agents and providers.
- Metrics per provider (calls, errors, p50/p95, breaker state) and per investigation (time to first update / brief, tokens, cost).
- The lab exports OpenTelemetry metrics, logs and traces; every lab log and span carries `service.version` = git sha.
- `/health` and `/ready` for every HTTP service.

---

## 19. API Design
- Lab API: versioned (`/v1`), envelope `{ data, meta, error: { code, message } }`, ISO-8601 UTC.
- Agent webhook: accepts Alertmanager's payload, returns `202 Accepted` + investigation id; results go out through `NotifyGateway`.

---

## 20. Data & Migrations
- Lab schema changes = Alembic migrations, reviewed and tested. (The `slow-query` scenario's dropped index is a fault, not a migration in the main chain.)
- Repositories return domain models, never ORM rows.

---

## 21. UI Standards
Not applicable: there is no UI. Grafana dashboards are provisioned as code in `deploy/local/grafana/`.

---

## 22. Dependencies
- One uv workspace, one `uv.lock`, exact pins.
- New dependency needs a one-line justification (why, license, size, maintenance) in the PR.
- Choose the newest **mutually compatible** set, documented in ADR 0003; one bump per PR.

---

## 23. Feature Flags & Releases
- New agent behaviour behind config flags (default off) until the benchmark confirms no regression.
- Semantic versioning; `CHANGELOG.md` (Keep a Changelog) per release.

---

## 24. Documentation
- `README.md` per part: purpose, how to run, how to test.
- ADRs for every non-obvious decision. Diagrams as code (Mermaid).
- Generated docs (schemas) come from code — never hand-maintained copies.

---

## 25. Developer Experience
- One command each: `make setup`, `make lint`, `make test`, `make check`, `make run-lab`, `make run-agent`.
- Pre-commit hooks: format, lint, types, `scripts/check-rules.sh`, secret scan.
- Fakes for every gateway so the agent runs fully offline in a demo mode.

---

## 26. Hard Don'ts
- ❌ Calling a provider or raw client from anywhere but its gateway.
- ❌ Provider-specific fields leaking into domain models.
- ❌ Business logic in entrypoints, routes or DB layers.
- ❌ Executing generated/dynamic code from untrusted sources.
- ❌ Floats for money, naive datetimes, hard-coded secrets.
- ❌ Copy-pasting instead of extracting shared logic.
- ❌ Trusting AI output, log content or alert payloads without validation.
- ❌ Global mutable state; blocking the event loop.
- ❌ Weakening a lint/type/test rule, adding a suppression, or skipping a test to make CI green.
- ❌ **Any agent action that changes the investigated system** — no writes, restarts, deploys, scaling or pushes. Ever.
- ❌ Pointing the agent or chaos commands at infrastructure the user doesn't own.
- ❌ Real customer data or secrets in the lab, fixtures or recorded evidence.
- ❌ Committing personal notes or study material (the repo is public; `learning/` is gitignored for that).

---

## 27. Definition of Done
- [ ] Layering + gateway rules respected (§2, §3); no duplication introduced
- [ ] Names follow §6; typed results/errors; no silent catches
- [ ] Input validated at boundaries; security & privacy rules respected
- [ ] Resilience for any new external call
- [ ] Logs/metrics with correlation id
- [ ] Tests per §11 passing; migrations tested if schema changed
- [ ] `make check` green; no new suppressions; budgets not regressed
- [ ] Behind a flag if it changes agent behaviour
- [ ] Config + `.env.example` updated; no secrets committed
- [ ] PROGRESS / ADR / CHANGELOG / INCIDENTS updated as needed
