# lab/CLAUDE.md — Python (FastAPI) rules for the target system

Applies to everything under this folder. Root `CLAUDE.md` still applies.
The lab is the system people **break on purpose**. It must look and behave like a real service, and its faults must be deliberate, isolated and reversible.

## Stack
- Python 3.13, FastAPI, Pydantic v2 + pydantic-settings, SQLAlchemy 2 (async) + asyncpg + Alembic, redis-py (async), structlog, OpenTelemetry SDK.
- Env/deps: `uv` workspace member `pagerless-lab`, lockfile at the repo root, exact pins.
- Quality: `ruff` (lint + format), `mypy --strict`, `import-linter`, `pytest` + `pytest-asyncio`.

## Layout
```
src/pagerless_lab/
  main.py            app factory (lazy, side-effect free), routers, middleware (correlation id, error envelope)
  container.py       the only place that wires settings, clients, repositories and services
  api/v1/            routers only — parse, call service, return envelope
  core/              config.py · errors.py · result.py · logging.py · clock.py
  domain/models/     frozen pydantic domain models
  domain/services/   business logic; repositories and cache injected via constructor
  integrations/      external services the app calls (none yet; same gateway pattern as root §3)
  db/                SQLAlchemy models · session · repositories
  jobs/              worker jobs (idempotent)
  faults/            deliberate bugs, one module per scenario, OFF by default
chaos/               `lab break|heal <scenario>` — one module per scenario
loadgen/             k6 scripts
tests/               mirrors src/
```

## Rules
- Async all the way for I/O.
- Wiring only in `container.py`; routes get services via `Depends`.
- Layers (import-linter): `api → domain.services → (db | integrations) → domain.models → core`.
- Settings via pydantic-settings; **startup** fails on a missing required env var (tested). `pagerless_lab.main:create_app` is a factory; importing `main` has no side effects.
- Envelope `{data, meta, error}`; one exception handler maps typed errors to status codes.
- Structured JSON logs with correlation id; every log and span carries `service.version` (git sha).
- **Faults:** each lives in `faults/<scenario>.py`, is enabled only by its flag (`LAB_FAULT_<SCENARIO>=1` or a chaos command), carries `# FAULT(<scenario>): <what is wrong on purpose>` and still passes lint and types. A fault may be slow, leaky or wrong; it may not be insecure.

## Enforced rules
Config lives in the repo-root `ruff.toml`, `mypy.ini` and `.importlinter` so `.claude/settings.json` can protect them.

| Rule | Enforced by |
|---|---|
| Layering (`api → services → db/integrations → models → core`) | import-linter contract "lab layers: routes call services; services use repositories; models import nothing above" |
| No `print` | ruff `T20` |
| No commented-out code | ruff `ERA` |
| No `Any` in signatures | ruff `ANN401` + `mypy --strict` |
| No blanket or stale `noqa` / `type: ignore` | ruff `PGH003`, `PGH004`, `RUF100`; mypy `ignore-without-code` |
| No naive datetimes | ruff `DTZ` |
| No `time.sleep` / `asyncio.sleep` / raw HTTP clients outside `core/clock.py` and integrations providers | ruff `TID251` banned-api with the replacement in the message |
| TODO links an issue; suppressions don't grow | `scripts/check-rules.sh` |

## Testing
- Unit: services with in-memory fake repositories; startup fail-fast; health endpoint.
- Integration (later): repositories against Postgres/Redis in Docker.
- Each fault has a test proving it is off by default and on with its flag.

## Commands
`make check` · `uv run pytest lab` · `make run-lab` (uvicorn, reload) · `uv run alembic upgrade head` (from Phase 2)
