# 0001 — Architecture and layering

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** owner + Claude

## Context
pagerless has two deployable parts: a **lab** (the system that gets broken) and an **agent** (the AI SRE that diagnoses it). They need to evolve independently, stay easy to extend (new agents, providers, scenarios) and be safe for AI-assisted development.

## Decision
- One repo, one uv workspace, two packages: `pagerless-lab` (`lab/`) and `pagerless` (`agent/`).
- **The parts never import each other** (import-linter `independence` contract). The agent sees the lab only through telemetry and git, exactly like it would see a real production system.
- Layers, dependencies pointing inward:
  - agent: `entrypoints → application → integrations | store → domain → core`
  - lab: `api | jobs → domain.services → db | integrations → domain.models → core`
- `container.py` per part is the composition root and the only module allowed to import providers.
- Each part has its own `core/` (config, result, errors, logging, clock). The small duplication is deliberate: a shared package would couple the victim system to the investigator.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| Two repos | Total isolation | Two CIs, harder to demo one-command | Friction for contributors |
| Shared `common` package | No duplicated `core/` | Couples lab and agent; lab changes could break the agent | Isolation matters more than ~150 duplicated lines |
| Flat modules, no layers | Fast to start | Agents and providers tangle quickly | Doesn't scale to 5 agents × 7 gateways |

## Consequences
- Good: boundaries are machine-checked; providers swap without touching callers; the lab is realistic because the agent can't cheat.
- Bad / trade-offs: some boilerplate (container, gateways with one provider); duplicated `core/`.
- Follow-ups: revisit shared code if a third Python part appears.

## Revisit when
A third Python part needs the same core primitives, or the duplicated `core/` modules start diverging.
