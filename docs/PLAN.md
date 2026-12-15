# PLAN.md — pagerless

> One-line pitch: break a real backend on purpose, and let a multi-agent AI diagnose it and draft a fix before the on-call engineer is online.
> Owner: Aryan Yadav (@Aryan-yadav15) · Audience: open source (on-call engineers, learners, AI-SRE builders) · Platforms: backend lab, CLI, AI pipeline · Budget: free locally; AWS mode on small credits

---

## 1. Problem & Vision
- **Problem:** when production breaks, on-call engineers lose the first 10–30 minutes digging through dashboards, logs, deploys and code. AI help usually means pasting logs into a chatbot by hand. Developers have no easy, realistic place to practise incidents or to test AI SRE agents against known failures.
- **Vision:** an alert fires and, within 30 seconds, a first update says what's probably wrong. Within 2 minutes a brief arrives: ranked causes with evidence, the suspect change, and a draft patch. The same lab gives anyone one-command, reproducible incidents and a scorecard to compare agents.
- **Non-goals (v1):** changing production in any way (agents are read-only; every fix is a human-approved suggestion); paging and on-call scheduling; Kubernetes; a web UI (Grafana and the CLI are the UI).

## 2. Users & Use Cases
| User | Job to be done | Frequency |
|---|---|---|
| On-call engineer | Open the alert and already see likely causes, evidence, the suspect commit and a draft patch | Per incident |
| Learner | Run `lab break <scenario>`, watch it in Grafana, diagnose it, compare with the agent | Weekly / ad hoc |
| AI-SRE builder | Run the benchmark against a new model or prompt and compare scores | Per change |

## 3. Core Principles (product + engineering)
1. **Read-only, human-approved.** Agents never write to the system they investigate. Patches are drafts.
2. **Evidence before AI.** Plain code gathers metrics, logs, traces and changes first; agents reason over one evidence bundle and never fetch data themselves.
3. **Small structured AI steps.** Every agent returns schema-validated JSON (cause, evidence, confidence). "Inconclusive" is a valid answer.
4. **Everything swappable.** Model, metrics, logs, change and notification sources are gateways with providers; local and AWS are just different providers.
5. **Free-first.** The full loop runs on a laptop with Docker and a Claude Code login. AWS mode is optional.
6. **Measured.** Every scenario has a known right answer; the scorecard proves (or disproves) that the agent works.

## 4. Architecture Overview
```
                  ┌───────────────────────── lab (target system) ─────────────────────────┐
 k6 load ───────► │ FastAPI API ──► Redis cache ──► Postgres        worker (queue jobs)     │
 lab break/heal ─►│   (faults/ toggled per scenario; Toxiproxy between app and deps)        │
                  └──────┬──────────────────────────────────────────────────────────────────┘
                         │ OpenTelemetry (metrics, logs, traces; deploy = git sha)
                         ▼
                OTel Collector ──► Prometheus ──► Alertmanager ──webhook──┐
                         ├───────► Loki                                  │
                         └───────► Tempo        (Grafana over all three) │
                                                                         ▼
 ┌──────────────────────────────────── agent (pagerless) ─────────────────────────────────────┐
 │ entrypoint (webhook / SQS / CLI) → dedupe (store) → collector ─► EvidenceBundle            │
 │   gateways: metrics · logs · traces · changes · code                                        │
 │                                                                                             │
 │ LangGraph: ┌ infra agent ┐                                                                  │
 │            ├ logs agent  ┤─► lead agent ─(≤1 verify query)─► Brief ─► notify gateway        │
 │            ├ change agent┤        ▲                                (console · markdown · …) │
 │            └ code agent  ┘        └── first update at ~30 s, full brief < 2 min             │
 │   all model calls ─► llm gateway ─► claude -p │ fake │ (API providers later)                │
 └─────────────────────────────────────────────────────────────────────────────────────────────┘
```
- **lab:** a small realistic backend plus chaos commands and load. It exists to be broken.
- **collector:** no AI. Gathers 30 minutes of metrics around the alert, error logs grouped into patterns (Drain3), recent deploys and config changes, and stack traces, in parallel, in 10–20 s.
- **specialist agents:** infra, logs and change agents run in parallel on the bundle; each returns a `Finding`.
- **code agent:** maps stack traces to file and line in a read-only checkout of the live commit, checks the last-good → current diff, drafts a patch.
- **lead agent:** merges findings into ranked `Hypothesis`es, may request one verification query (run by plain code), writes the `Brief`.
- **store:** investigation state and duplicate-alert suppression (SQLite locally, DynamoDB on AWS).
- **bench:** break → investigate → score → heal, per scenario.

**Main flow:** alert → entrypoint dedupes → collector builds the bundle → first update (top signal) at ~30 s → specialists in parallel → lead ranks, optionally verifies → brief sent through the notify gateway → investigation stored.

## 5. External Services (Gateways)
| Domain | Gateway | Providers (priority) | Free? | Official? | Risk |
|---|---|---|---|---|---|
| llm | `LlmGateway` | ClaudeCode (`claude -p`) → Fake; later AnthropicApi, OpenAI, Ollama | Claude Code: within your plan; API: paid | Yes | Plan terms and rate limits for automated use; check before bench runs |
| metrics | `MetricsGateway` | Prometheus → Fake; later CloudWatch | Yes | Yes | — |
| logs | `LogsGateway` | Loki → Fake; later CloudWatch Logs Insights | Yes (CloudWatch: per GB scanned) | Yes | Query cost on AWS |
| traces | `TracesGateway` | Tempo → Fake; later X-Ray | Yes | Yes | — |
| changes | `ChangesGateway` | Git + local deploy log → Fake; later ECS deployments + CloudTrail | Yes | Yes | — |
| code | `CodeGateway` | Local git worktree (read-only) | Yes | Yes | Prompt injection via repo content |
| notify | `NotifyGateway` | Console → Markdown file; later Slack, Discord, Teams | Yes | Yes | — |

The investigation store is a repository (SQLite → DynamoDB), not a gateway.

## 6. Data Model
- `Alert(id, source, name, service, severity, started_at, labels)`: normalized from Alertmanager/CloudWatch. Agent-owned.
- `EvidenceBundle(alert, window, metrics[], log_patterns[], stack_traces[], changes[], live_commit)`: built by the collector; read-only input to every agent. Agent-owned, persisted per investigation.
- `Finding(agent, suspected_cause, evidence[], confidence)`: one per specialist.
- `Hypothesis(rank, cause, evidence[], confidence, suggested_actions[], owner_hint)`.
- `Brief(investigation_id, status: inconclusive|ranked, hypotheses[], patch?, timings)`.
- `Investigation(id, alert_fingerprint, status, created_at, bundle_ref, brief_ref, timings, cost)`: in the store.
- `Scenario(name, type, break, heal, expected_cause, expected_file?, expected_function?)`: `bench/scenarios.yaml`.
- Lab app: a small shop-like domain (products, orders) in Postgres, cached in Redis. Lab-owned.

## 7. Features
### 7.1 v1 (must-have)
- **Local lab** — API + Redis + Postgres + worker with OpenTelemetry, Docker Compose, observability stack, k6 load. `lab break <scenario>` / `lab heal`. Done when `cache-down` shows a cache stampede in Grafana and `lab heal` restores it.
- **Evidence collector** — parallel fetch through gateways → `EvidenceBundle` JSON. Done when one command prints a clean bundle for `cache-down`.
- **LLM provider layer** — `LlmGateway`, ClaudeCode and Fake providers, schema validation with one retry. Done when a test agent returns valid JSON through both providers.
- **Multi-agent investigation** — LangGraph fan-out (infra, logs, change), lead agent, one verify round, two-stage output (first update, full brief). Done when an Alertmanager alert for `cache-down` produces a correct brief in < 2 min.
- **Code agent** — commit-tagged deploys, diff since last good, stack trace → file:line, draft patch; read-only tools. Done when `n-plus-one` is traced to the right file and function.
- **Benchmark** — ≥ 5 scenarios in `bench/scenarios.yaml`, `pagerless bench run`, results table (top-1/top-3, time to first update and to brief, cost, honest "inconclusive"). Done when the table is generated from one command.
- **AWS mode** — the same lab on ECS/ElastiCache/RDS via Terraform; CloudWatch → EventBridge → SQS → runner; AWS providers for metrics, logs, changes. Done when rebooting ElastiCache triggers a brief automatically.

### 7.2 Later
Slack / Discord / Teams notify providers; Anthropic API, OpenAI, Ollama providers and a per-provider scorecard column; remaining scenarios (`pool-exhaustion`, `ttl-change`, `slow-query`, `traffic-spike`, `noisy-neighbour`); runner on ECS Fargate; Langfuse / OpenTelemetry GenAI traces of agent steps; Kubernetes (Helm on kind).

### 7.3 Not doing (and why)
- Auto-remediation: unsafe and against principle 1.
- Paging and on-call schedules: PagerDuty/Opsgenie already do this well.
- A web dashboard: Grafana plus a Markdown brief is enough for v1.

## 8. Stack
| Part | Stack | Why | Rejected alternative |
|---|---|---|---|
| lab | Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2 async, Redis, Postgres, structlog, OpenTelemetry SDK | Small, realistic, easy to break; ORM makes N+1 and leaks realistic | Node/TypeScript: a second language with no gain |
| agent | Python 3.13, LangGraph (graph only), Pydantic v2, asyncio, Typer, Drain3, structlog | Parallel fan-out, shared state and streaming; strong schema validation | Plain `asyncio.gather`: simpler but no routing/state/streaming story; CrewAI/AutoGen: too much hidden behaviour |
| local observability | OTel Collector, Prometheus, Alertmanager, Grafana, Loki, Tempo | Open-source standard; same OTel code works on AWS | Elastic stack: heavier on a laptop |
| load & chaos | k6, Toxiproxy (local), AWS FIS (AWS) | Real tools, not ad hoc scripts | Locust: fine, but k6 scenarios/thresholds suit SLO-style tests |
| AWS infra | Terraform, S3 state with locking | Industry standard, plan-on-PR | CDK: ties infra to one cloud's language |
| tooling | uv workspace, ruff, mypy --strict, import-linter, pytest, pre-commit + gitleaks, GitHub Actions | Fast, strict, standard | Poetry: slower, no workspaces |

## 9. Repo Structure
```
lab/            pagerless-lab: src/pagerless_lab/{api, core, domain, integrations, db, jobs, faults}, chaos/, loadgen/, tests/
agent/          pagerless: src/pagerless/{core, domain, application, integrations, store, entrypoints}, prompts/, tests/
bench/          scenarios.yaml, results/
deploy/local/   compose.yaml + configs for otel, prometheus, alertmanager, grafana, loki, tempo
infra/          Terraform (AWS mode)
schemas/        JSON Schema generated from the agent's Pydantic models
docs/ scripts/ .claude/ .github/
```

## 10. Roadmap
| Phase | Scope | Done when |
|---|---|---|
| 0. Setup | Skeleton, rules, CI, tooling | `make check` green; both parts' tests pass |
| 1. LLM spike (riskiest unknown) | `LlmGateway`, ClaudeCode + Fake providers, one agent over a hand-written evidence bundle | `claude -p` returns valid, correct JSON for `cache-down` evidence, with latency and limits measured |
| 2. Local lab + `cache-down` | App, Redis, Postgres, worker, Compose, OTel → Prometheus/Loki/Tempo/Grafana, k6, `lab break/heal` | Stampede visible in Grafana; heal restores it |
| 3. Evidence collector | Metrics, logs, traces, changes gateways (local providers), Drain3, bundle schema | One command prints a clean bundle for `cache-down` |
| 4. Multi-agent investigation | LangGraph graph, three specialists, lead, verify round, store, Alertmanager webhook, console + Markdown notify | Alert → correct brief in < 2 min |
| 5. Code agent + `n-plus-one` | Commit tagging, deploy diffs, trace mapping, draft patch | Right file and function named |
| 6. Benchmark | ≥ 5 scenarios, `bench run`, results table | Scorecard generated in one command |
| 7. AWS mode | Terraform stack, CloudWatch alarms, EventBridge → SQS, read-only IAM, AWS providers | ElastiCache reboot → brief automatically |
| 8. Launch | Slack provider, README GIF, docs, posts | Published |

## 11. Distribution & Policies
Open source on GitHub (MIT). Environments: `local` (Docker Compose) and `aws`. No hosted service. Users bring their own Claude Code login or API keys.

## 12. Cost Model
- Local mode: free (Docker, open-source tools, Claude Code within the user's plan).
- AWS mode: ECS Fargate, ElastiCache, RDS, CloudWatch queries and NAT (avoid) cost money. Controls: budget alerts, smallest sizes, single AZ, no NAT gateway where possible, `terraform destroy` after every session.
- Model cost: measured per investigation (calls, tokens) and shown in the scorecard.

## 13. Risks & Mitigations
| Risk | Mitigation |
|---|---|
| `claude -p` startup latency per call | Parallel calls, few agent calls per investigation; measured in Phase 1 |
| Claude Code usage limits / terms for automated use | Cap concurrency; Fake provider for tests; confirm plan terms in Phase 1; API provider as fallback |
| Agent confident but wrong | Ranked hypotheses with evidence and confidence; "inconclusive" allowed and scored |
| Prompt injection through logs or repo content | Untrusted data delimited; agents read-only; code agent limited to Read/Grep/Glob; outputs schema-checked |
| Lab's deliberate bugs fight the strict rules | Faults isolated in `lab/src/pagerless_lab/faults/`, off by default, marked intentional |
| AWS bill | Budget alerts, smallest sizes, destroy every session |
| Scope creep | Finish Phase 4 end to end on one scenario before adding more |

## 14. Legal & Ethical Lines
- Never point the agent at systems you don't own or aren't authorized to inspect.
- No real customer data in the lab; generated data only.
- Respect model providers' terms for automated use.
- Logs and evidence sent to a hosted model leave your machine: document this and support local models later.

## 15. Open Questions
- Which LLM API provider to add second (Anthropic API vs Ollama for fully local runs)?
- Langfuse vs plain OpenTelemetry GenAI spans for agent observability?

## 16. First Tasks
1. Phase 1: define `Finding` / `Brief` schemas and the `LlmProvider` protocol + `LlmGateway`.
2. `FakeLlmProvider` with recorded responses; `ClaudeCodeLlmProvider` wrapping `claude -p --output-format json`.
3. Hand-write a `cache-down` evidence bundle fixture and run one infra agent over it; measure latency and validity.
