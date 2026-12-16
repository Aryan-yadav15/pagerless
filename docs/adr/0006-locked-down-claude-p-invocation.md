# 0006 — How `claude -p` is invoked, and Phase 1 spike results

- **Status:** Accepted
- **Date:** 2026-12-16
- **Deciders:** owner + Claude

## Context
ADR 0005 chose `claude -p` as the first LLM provider, pending a Phase 1 spike to measure latency and validity. A plain `claude -p` call is not a neutral model call. By default it loads the user's settings, hooks, plugins and MCP servers. It auto-discovers `CLAUDE.md` from the working directory, offers tools, and saves the session. All of that would put unrelated context into an incident diagnosis and give the model tools it must not have (CLAUDE.md §10).

Facts measured on Claude Code 2.1.311, macOS, default model (`claude-opus-5-5`):
- A trivial prompt with default settings took about 6 s wall time. The same prompt with `--setting-sources ""` took about 1.4 s.
- `--json-schema` returns the parsed answer in `structured_output` next to the text `result`.
- `--bare` skips keychain reads, which would break subscription logins, so it isn't used.
- Spike: `pagerless spike infra --bundle agent/tests/bundles/cache_down.json --runs 3`:

| Run | Valid on first attempt | Correct cause (Redis down → DB load → latency) | Unknown citations | Latency | Tokens in / out |
|---|---|---|---|---|---|
| 1 | yes | yes (0.85) | 0 | 11.3 s | 11,648 / 1,037 |
| 2 | yes | yes (0.82) | 0 | 11.3 s | 11,649 / 979 |
| 3 | yes | yes (0.85) | 0 | 11.3 s | 11,650 / 1,034 |

`total_cost_usd` was about $0.025 per warm call ($0.11 on the first call, which also wrote the prompt cache). On a subscription plan that figure is the list-price equivalent, not a charge.

## Decision
`ClaudeCodeLlmProvider` runs:
`claude -p --output-format json --tools "" --setting-sources "" --strict-mcp-config --no-session-persistence --system-prompt <prompt file> --json-schema <schema>`
- It runs without a shell, in a new empty temp directory, with the prompt (including the evidence) sent on stdin.
- The gateway still validates the answer against the Pydantic type. `--json-schema` helps the model but isn't trusted on its own.
- A call cancelled by the gateway's timeout kills the process.
- The code agent (Phase 5) will be the only caller that enables tools: Read, Grep and Glob, in a read-only checkout.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| Default `claude -p` | Simplest | User hooks, plugins, MCP and CLAUDE.md leak in; tools available; ~4× slower | Unsafe and slow |
| `--bare` | Strips the most | Skips keychain, so subscription logins break | Breaks the zero-setup goal |
| Schema in the prompt only | Works with every provider | More retries | Kept as well: the gateway always writes the schema into the prompt |

## Consequences
- Good: the 30 s first update and 2 min brief look reachable. Specialists run in parallel (about 11–15 s), then the lead runs once (about 11 s).
- Bad / trade-offs: about 11.6k input tokens per specialist call, mostly metric points as indented JSON. Compacting the rendering (fewer points, no indent) is the first lever if latency or limits get tight.
- Follow-ups:
  - Terms checked 2026-12-16 against https://code.claude.com/docs/en/legal-and-compliance. Each user running the unmodified binary with their own subscription for "ordinary, individual usage" is allowed. The page forbids routing requests through plan credentials "on behalf of their users" and collecting or intermediating credentials, so pagerless never handles credentials. Anyone running pagerless as a service for others must use an API-key provider (the README must say so). Scripted calls share the user's 5-hour and weekly limits; use `PAGERLESS_LLM__CLAUDE_CODE__MODEL` (e.g. `sonnet`) for routine and benchmark runs to spare the Opus allowance.
  - Record the CLI version in each investigation's metadata (Phase 4).
  - Re-record `agent/tests/fixtures/claude_code/success.json` when the CLI's output format changes.

## Revisit when
A Claude Code release changes these flags or the JSON envelope, or specialist latency goes above 20 s.
