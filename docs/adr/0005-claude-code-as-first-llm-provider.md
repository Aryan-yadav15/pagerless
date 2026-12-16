# 0005 — `claude -p` as the first LLM provider

- **Status:** Accepted. Latency and validity validated in Phase 1 (see [0006](0006-locked-down-claude-p-invocation.md)); terms checked (individual use only)
- **Date:** 2026-12-15
- **Deciders:** owner + Claude

## Context
The agents need a capable model. Users of an open-source tool shouldn't need an API key to try it, and the code agent needs to read a repository with restricted tools.

## Decision
The first provider in `LlmGateway` is `ClaudeCodeLlmProvider`, which runs `claude -p --output-format json` as a subprocess, using the user's Claude Code login. For the code agent it runs inside a read-only checkout with only Read, Grep and Glob allowed. `FakeLlmProvider` (recorded responses) is built at the same time for tests. API providers (Anthropic, OpenAI, Ollama) come later behind the same protocol.

## Alternatives considered
| Option | Pros | Cons | Why rejected (for now) |
|---|---|---|---|
| Anthropic API first | Lower latency per call, clear usage terms | Needs a paid key to try the project | Higher barrier for users; added later |
| Ollama first | Fully local and private | Weaker diagnoses on laptop-sized models | Added later for privacy-minded users |

## Consequences
- Good: zero-setup for Claude Code users; the code agent gets a proven read-only tool sandbox.
- Bad / trade-offs: process start-up latency per call; usage limits and terms for automated use must be checked (Phase 1 measures latency and confirms terms before any benchmark runs).
- Follow-ups: record the CLI version in each investigation's metadata, since flags and JSON output can change between releases.

## Revisit when
Phase 1 shows latency or limits make the < 2 min brief impossible, or the terms don't allow this kind of automated use.
