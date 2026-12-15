# agent/CLAUDE.md — Python rules for the AI SRE agent

Applies to everything under this folder. Root `CLAUDE.md` still applies (§3 gateways, §10 AI rules, §16 security).

## Stack
- Python 3.13, Pydantic v2 + pydantic-settings, asyncio, LangGraph (graph runtime only — no LangChain model wrappers), Typer (CLI), structlog, Drain3 (log patterns). Later: FastAPI for the webhook, boto3 for AWS providers.
- Env/deps: `uv` workspace member `pagerless`, lockfile at the repo root, exact pins.
- Quality: `ruff`, `mypy --strict`, `import-linter`, `pytest` + `pytest-asyncio`.

## Layout
```
src/pagerless/
  container.py         composition root: settings → providers → gateways → store → use cases
  core/                config.py · errors.py · result.py · logging.py · clock.py
  domain/              frozen models: Alert, EvidenceBundle, Finding, Hypothesis, Brief, Investigation, Scenario
  application/         use cases: collect_evidence, investigate_alert, run_benchmark
    graph.py           the LangGraph workflow (nodes, edges, state)
    agents/<name>/     one folder per agent: agent function + output schema reference
  integrations/<domain>/   base.py (Protocol) · gateway.py (only public entry) · mappers.py · providers/
  store/               investigation repository (SQLite now, DynamoDB later)
  entrypoints/         cli.py (Typer) · webhook.py (Alertmanager) · sqs_runner.py (AWS)
prompts/               <agent>.v1.md — versioned prompt files
config/                providers.yaml · agents.yaml (model per role, timeouts, flags)
tests/                 mirrors src/; fakes/ · contracts/ · fixtures/<provider>/ · bundles/ (recorded evidence)
```

## Rules
- The graph is the only place that knows the order of agents. Agents are plain async functions: `(state slice) -> Result[Finding]`.
- Agents receive the `EvidenceBundle`; they never fetch data. The lead agent's single verification query is executed by plain code through a gateway.
- Every LLM call: prompt file + response schema + `LlmGateway`. One retry with the validation error.
- Untrusted text (logs, traces, alert labels, repo content) goes into prompts only inside delimited data blocks.
- `container.py` is the only module that imports providers.
- CLI exit codes: 0 ok, 1 investigation inconclusive, 2 usage error, 3 provider failure.

## Enforced rules
Config lives in the repo-root `ruff.toml`, `mypy.ini` and `.importlinter`.

| Rule | Enforced by |
|---|---|
| Layers (`entrypoints → application → integrations/store → domain → core`) | import-linter contract "agent layers" |
| Domain is pure (no LangGraph, Typer, HTTP, DB, AWS) | import-linter forbidden contract "domain imports no frameworks" |
| Providers are private | import-linter forbidden contracts "use the gateway, not providers" (application, entrypoints, store) |
| No `print` | ruff `T20` (the CLI prints through `typer.echo` / the console notify provider) |
| No commented-out code | ruff `ERA` |
| No `Any` in signatures | ruff `ANN401` + `mypy --strict` |
| No blanket or stale suppressions | ruff `PGH003`, `PGH004`, `RUF100`; mypy `ignore-without-code` |
| No naive datetimes | ruff `DTZ` |
| No `subprocess`, raw HTTP clients or sleeps outside providers / `core/clock.py` | ruff `TID251` banned-api with the replacement in the message |
| TODO links an issue; suppressions don't grow | `scripts/check-rules.sh` |
| Prompts are files, LLM output is schema-validated | Review: `architecture-reviewer` (not reliably lintable) |

## Testing
- Contract suite per gateway domain, parametrized over providers (fixtures, no network).
- Gateway behaviour tests: fallback, cache, breaker, timeout, all-fail.
- Agent golden tests: recorded bundle + `FakeLlmProvider` → expected routing and merged brief.
- Real-model quality is measured by `bench/`, not by unit tests.

## Commands
`make check` · `uv run pytest agent` · `uv run pagerless --help` · `make run-agent`
