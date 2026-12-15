# 0002 — Gateway / provider pattern for every external source

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** owner + Claude

## Context
The agent must run against very different backends: local (Prometheus, Loki, Tempo, git) and AWS (CloudWatch, X-Ray, ECS, CloudTrail), with different model providers (`claude -p` now, APIs and local models later) and different notification targets (console now; Slack, Discord, Teams later). Tests and demos must run offline.

## Decision
Every external capability is a **domain** with one gateway and a provider protocol (root `CLAUDE.md` §3): `llm`, `metrics`, `logs`, `traces`, `changes`, `code`, `notify`. Gateways own timeouts, retries, breakers, caching and mapping to domain models; providers are private. Every domain ships a Fake provider. "Local vs AWS" is just provider configuration.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| Call clients directly from agents/collector | Less code | Local/AWS switches leak everywhere; untestable offline | Breaks principle "everything swappable" |
| LangChain integrations / model wrappers | Many ready adapters | Heavy, hidden behaviour, frequent API churn | We need simple, explainable code and schema control |
| LiteLLM for models only | Many model providers via one API | Doesn't cover `claude -p`; only solves one domain | Can still become one provider behind `LlmGateway` later |

## Consequences
- Good: adding Slack, CloudWatch or a new model is one provider + mapper + config line; the whole agent runs offline with fakes.
- Bad / trade-offs: a gateway exists even for a single provider.
- Follow-ups: shared resilience helpers (breaker, retry, cache) in `core/` when the second gateway lands.

## Revisit when
A domain never gains a second provider after Phase 7 (consider collapsing it).
