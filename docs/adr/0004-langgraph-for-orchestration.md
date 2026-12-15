# 0004 — LangGraph for agent orchestration (graph only)

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** owner + Claude

## Context
An investigation is a small workflow: fan out to specialists in parallel, fan in to a lead agent, optionally loop once for a verification query, and emit a first update before the full brief. We need parallelism, shared state, conditional routing and streaming of partial results.

## Decision
Use **LangGraph's graph runtime only**: `StateGraph`, nodes, edges, conditional routing, streaming. Model calls do **not** use LangChain wrappers; every node calls our own `LlmGateway` (ADR 0002). Agents stay plain async functions, so they can be tested without LangGraph.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| Plain `asyncio.gather` + hand-written control flow | Simplest, zero deps | Routing, loops and streaming hand-rolled; less to show for multi-agent design | Viable fallback if LangGraph becomes a burden |
| CrewAI / AutoGen | High-level "agent team" abstractions | Hidden prompts and control flow; harder to explain and test | Explainability matters more |
| AWS Step Functions | Managed, visual | AWS-only; local mode would differ | Must run identically on a laptop |

## Consequences
- Good: the graph is explicit (nodes, edges, state); parallel specialists come for free; partial results can stream to the notify gateway.
- Bad / trade-offs: a framework dependency with API churn (INCIDENTS watch-list); pins Python to 3.13 (ADR 0003).
- Follow-ups: keep the graph in one file (`application/graph.py`) so the whole flow reads top to bottom.

## Revisit when
LangGraph makes a breaking change we'd have to absorb, or the graph stays a straight line with no routing (then plain asyncio is enough).
