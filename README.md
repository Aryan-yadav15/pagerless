# pagerless

**Break a real backend on purpose. Let a multi-agent AI diagnose it before you're awake.**

pagerless is two things:

1. **A lab** you can break: a small, realistic backend (API, Redis, Postgres, worker) with metrics, logs and traces already wired up. `lab break cache-down` causes a real incident; `lab heal` fixes it. Runs on your laptop with Docker, or on AWS.
2. **An AI SRE agent**: when an alert fires, plain code gathers the evidence (metrics, logs, traces, recent deploys), specialist agents analyse it in parallel, and a lead agent ranks the likely causes into a brief, with the suspect commit and a draft patch when the bug is in code.

Goal: a first update within **30 seconds** of the alert and a full brief within **2 minutes**.

> **Read-only by design.** The agent never changes the system it investigates. Every fix is a suggestion a human approves.

**Status:** early. Phase 1 is done: the LLM gateway, the Claude Code provider and a first infra agent diagnose a recorded `cache-down` incident correctly (3/3 runs, ~11 s each; see [ADR 0006](docs/adr/0006-locked-down-claude-p-invocation.md)). The lab comes next. Roadmap: [`docs/PLAN.md`](docs/PLAN.md), status: [`docs/PROGRESS.md`](docs/PROGRESS.md).

## How it works
```mermaid
flowchart LR
  A[Alert] --> C[Evidence collector<br/>metrics · logs · traces · changes]
  C --> I[Infra agent] & L[Logs agent] & G[Change agent] & K[Code agent]
  I & L & G & K --> D[Lead agent<br/>rank · verify once]
  D --> B[Brief<br/>causes · evidence · patch]
```

## Quick start
Requires [uv](https://docs.astral.sh/uv/) and Python 3.13 (uv installs it for you).
```bash
cp .env.example .env
make setup     # install dependencies and git hooks
make check     # format, lint, strict types, import boundaries, tests
make run-lab   # lab API on http://127.0.0.1:8000/health
uv run pagerless --help
uv run pagerless spike infra --bundle agent/tests/bundles/cache_down.json   # one real model call
```

## Using Claude Code as the model
By default the agent calls the official `claude` CLI (`claude -p`) with **your own** Claude Code login. You need Claude Code installed and signed in.
- This is meant for **individual use** on systems you own, as Anthropic's [legal and compliance terms](https://code.claude.com/docs/en/legal-and-compliance) describe. pagerless never reads, stores or forwards your credentials, and it runs the binary unmodified.
- **Don't run pagerless as a service for other people on your subscription.** For that, use an API-key provider (planned).
- Calls count against your plan's 5-hour and weekly limits. Set `PAGERLESS_LLM__CLAUDE_CODE__MODEL=sonnet` to use a lighter model for routine runs.
- Calls are locked down: no tools, no user settings or MCP servers, no saved session.

## Using Gemini as the model
pagerless can also call Google's Gemini API with your own API key (from [AI Studio](https://aistudio.google.com)). In `.env`:
```bash
PAGERLESS_LLM__PROVIDERS='["gemini"]'      # or '["claude_code", "gemini"]' to fall back to Gemini
PAGERLESS_LLM__GEMINI__API_KEY=...         # never commit this
PAGERLESS_LLM__GEMINI__MODEL=gemini-3.5-flash-lite
```
- On Google's **unpaid tier, prompts and answers may be used to improve Google's products**. Only send lab data.
- The response doesn't include a price, so the cost shows as 0. Token counts are reported.

## Using other models through an OpenAI-compatible service
pagerless can call any service that speaks OpenAI's `/chat/completions` format. The defaults point at [AICredits](https://aicredits.in), a prepaid router in front of Claude, GPT, Gemini, DeepSeek and others. Changing the model is a config change ([ADR 0008](docs/adr/0008-adapt-llm-providers-by-wire-format.md)):
```bash
PAGERLESS_LLM__PROVIDERS='["openai_compatible"]'
PAGERLESS_LLM__OPENAI_COMPATIBLE__API_KEY=sk-live-...          # never commit this
PAGERLESS_LLM__OPENAI_COMPATIBLE__MODEL=google/gemini-3.8-flash  # or openai/gpt-6-luna, deepseek/deepseek-v4.1-flash, ...
```
- AICredits keeps prompts and answers for 7 days and says it doesn't train on them. It is a third party between you and the model vendor and has no security certification. **Only send lab data.**
- Set a budget limit on the key in the AICredits dashboard; an empty wallet shows up as `http 402`.
- Cost shows as 0 for now (AICredits reports it in INR; pagerless doesn't store a currency yet). Token counts are reported.
- AICredits repairs malformed JSON in JSON mode, so schema-retry counts through it can look better than the model's raw output.

## Repository
| Folder | What |
|---|---|
| `lab/` | The target system you break (FastAPI) |
| `agent/` | The AI SRE (`pagerless` CLI and package) |
| `bench/` | Scenarios with known answers, and the scorecard |
| `deploy/local/` | Docker Compose and observability stack (coming in Phase 2) |
| `infra/` | Terraform for AWS mode (coming in Phase 7) |
| `docs/` | Plan, progress, incidents, architecture decisions |

## Privacy
When the agent uses a hosted model, the evidence it sends (log excerpts, metrics, stack traces, code) leaves your machine. Use the lab with generated data, and keep secrets out of logs. A local-model provider is on the roadmap.

## Contributing
New chaos scenarios are the easiest place to start: see "Add a chaos scenario" in [`CLAUDE.md`](CLAUDE.md) §14. Run `make check` before opening a PR.

## License
MIT
