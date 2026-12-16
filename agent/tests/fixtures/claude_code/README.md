# claude_code fixtures

- `success.json`: recorded from Claude Code 2.1.311 (`claude -p --output-format json --json-schema …`), trimmed to the fields the mapper reads plus a few for context.
- `*.synthetic.json`: hand-written error envelopes in the same shape (an error can't be triggered on demand). Re-record when the CLI's format changes (INCIDENTS watch-list).
