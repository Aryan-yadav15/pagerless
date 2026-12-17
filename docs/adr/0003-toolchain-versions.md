# 0003 — Toolchain versions

- **Status:** Accepted
- **Date:** 2026-12-15
- **Deciders:** owner + Claude

## Context
We pin the newest set of versions that are **officially compatible with each other**, checked against PyPI metadata (`requires_python`, trove classifiers, published wheel tags) on 2026-12-15, not from memory.

## Decision
**Python 3.13** (`requires-python = ">=3.13,<3.14"`, `.python-version`).

Evidence: every compiled dependency we need ships cp312–cp315 wheels (asyncpg 0.32.0, pydantic-core 2.50.5, greenlet 3.5.6, grpcio 1.86.1, orjson 3.13.0, ormsgpack 1.13.1, xxhash 4.1.0, uvloop 0.24.0, httptools 0.9.0), and most libraries declare 3.15. But **LangGraph 1.3.3 declares support only up to Python 3.13** (classifiers 3.11–3.13), so 3.13 is the newest version every part officially supports.

| Package | Version | Used by | Notes |
|---|---|---|---|
| fastapi | 0.168.1 | lab | |
| starlette | 1.10.0 | lab (via fastapi) | |
| uvicorn | 0.57.0 | lab | |
| pydantic | 2.14.4 | both | |
| pydantic-settings | 2.16.4 | both | |
| structlog | 26.1.0 | both | |
| typer | 0.29.3 | agent | |
| httpx2 | 2.18.1 | agent (Gemini and OpenAI-compatible providers; later Prometheus/Loki/Tempo providers) + dev (FastAPI TestClient) | Starlette deprecated `httpx` for its test client in favour of `httpx2` |
| ruff | 0.17.7 | dev | |
| mypy | 2.4.1 | dev | with the pydantic plugin |
| import-linter | 2.17 | dev | |
| pytest | 9.2.0 | dev | |
| pytest-asyncio | 1.5.0 | dev | |
| uv / uv_build | 0.13.x | build | `uv_build>=0.13.15,<0.14` |
| pre-commit | 4.7.0 | dev tool | |
| gitleaks | v8.30.1 | pre-commit + CI | |
| actions/checkout | v7.0.1 (`3d3c42e…`) | CI | pinned by commit SHA |
| astral-sh/setup-uv | v10.4.2 (`36300ba…`) | CI | pinned by commit SHA |

**Planned, resolved when first used** (checked today, will be re-checked on introduction): langgraph 1.3.3, sqlalchemy 2.1.10, asyncpg 0.32.0, alembic 1.20.1, redis 8.2.1, opentelemetry-sdk 1.46.1 / instrumentation 0.67b1, boto3 1.45.x, drain3 0.9.11.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| Python 3.15 (installed locally) | Newest | LangGraph doesn't declare support | Not officially compatible |
| Python 3.14 | Newer | Same LangGraph gap | Same |
| Version ranges instead of pins | Fewer bump PRs | Non-reproducible builds | Exact pins + one lockfile |

## Consequences
- Good: reproducible installs (`uv sync --locked` in CI).
- Bad / trade-offs: **drain3 0.9.11 was released in 2022** and declares only Python 3.6–3.7. It's pure Python and likely works, but it's a maintenance risk (INCIDENTS watch-list). If it fails on 3.13, write a small template-mining grouper instead.
- `opentelemetry-instrumentation-*` packages are still `b` (beta) releases; that is how the project versions them, not an unstable choice.
- Follow-ups: Docker base image (`python:3.13-slim`) and observability image tags pinned in Phase 2 and added here.

## Revisit when
LangGraph declares Python 3.14+ support (then move to the newest common version), or drain3 fails to install.
