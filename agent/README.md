# pagerless (agent)

The AI SRE. When an alert fires it gathers evidence with plain code (metrics, logs, traces, recent changes), runs specialist agents in parallel over that evidence, and has a lead agent rank the likely causes into a brief, with a draft patch when the cause is in code.

It is **read-only**: it never changes the system it investigates. Every fix is a suggestion for a human.

**Status:** skeleton. The CLI runs (`pagerless version`, `pagerless doctor`); the LLM provider layer is Phase 1 (see `docs/PLAN.md`).

## Run
```bash
cp .env.example .env        # once, from the repo root
uv run pagerless --help
```

## Test
```bash
uv run pytest agent
```

## Layout
See `agent/CLAUDE.md`.
