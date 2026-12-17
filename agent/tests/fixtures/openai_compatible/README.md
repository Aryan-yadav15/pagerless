# openai_compatible fixtures

`/chat/completions` responses from AICredits (aicredits.in/docs, read 2026-12-17).

- `success.json`: recorded from `anthropic/claude-haiku-5.5` via AICredits on 2026-12-17 (tiny prompt, JSON mode, `max_completion_tokens: 200`). The opaque `reasoning_details[].signature` is replaced with `"trimmed"`; the mapper ignores it, along with `content_filter_results`, `usage.cost`, `cost_details` and `latency_ms`. The response names the model `claude-haiku-5-5`, not the requested id.
- `success.synthetic.json`: the documented OpenAI shape plus AICredits' extras (`usage.cost` in INR, `completion_tokens_details.reasoning_tokens`); the mapper must ignore both.
- `length.synthetic.json`: an answer cut off at `max_completion_tokens` (`finish_reason: length`).

Re-record when the format changes (INCIDENTS watch-list). Responses carry no key.
