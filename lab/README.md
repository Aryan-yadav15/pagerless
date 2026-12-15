# pagerless-lab

The system you break on purpose: a small shop-style API with Redis, Postgres and a background worker, fully instrumented with OpenTelemetry. Chaos commands (`lab break <scenario>`, `lab heal`) cause real, reproducible incidents for the pagerless agent (or you) to diagnose.

**Status:** skeleton. The API serves `/health` and `/ready`; Redis, Postgres, the worker, faults and chaos commands arrive in Phase 2 (see `docs/PLAN.md`).

## Run
```bash
cp .env.example .env        # once, from the repo root
make run-lab                # http://127.0.0.1:8000/health
```

## Test
```bash
uv run pytest lab
```

## Layout
See `lab/CLAUDE.md`. Deliberate bugs live only in `src/pagerless_lab/faults/`, off by default.
