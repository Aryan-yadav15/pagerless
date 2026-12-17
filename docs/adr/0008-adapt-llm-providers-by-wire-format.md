# 0008 — LLM adapters are per wire format, not per company; AICredits goes through the OpenAI-compatible one

- **Status:** Accepted
- **Date:** 2026-12-17
- **Deciders:** owner (Aryan Yadav, @Aryan-yadav15). The owner chose a format-based adapter and the OpenAI format for AICredits; Claude implemented it.

## Context
The owner wants to compare more models (GPT, DeepSeek, Claude Haiku/Sonnet, Gemini) without a separate account for each. AICredits (aicredits.in) is a prepaid INR router in front of many model vendors. It accepts three formats, OpenAI `/v1/chat/completions`, Anthropic `/v1/messages` and Gemini `generateContent`, and every chat model works with each of them ("Every chat model works on all three chat paths"). The docs call chat completions "the most fully featured surface".

Many other services speak the OpenAI chat format too: OpenAI itself, OpenRouter and Ollama (PLAN §7.2 lists OpenAI and Ollama as future providers). A provider written for one company would be copied for each of them.

## Decision
One adapter per **wire format**: `OpenAiCompatibleLlmProvider` + `OpenAiCompatibleMapper` (`integrations/llm/providers/openai_compatible.py`, `mappers.py`). Which service and which model it uses is config: `PAGERLESS_LLM__OPENAI_COMPATIBLE__BASE_URL` and `__MODEL` (defaults: AICredits, `anthropic/claude-haiku-5.5`). Switching between GPT, Claude, Gemini or DeepSeek on AICredits is one env change, with no code change.

What the adapter sends, and why:
- `Authorization: Bearer <key>`: the key is never put in the URL.
- `response_format: {"type": "json_object"}`. AICredits supports strict `json_schema` only for some models ("Via tool calling" for Claude, "Partial" for Gemini), and the gateway already writes the schema into the prompt and validates the answer.
- `max_completion_tokens` (default 8192): AICredits documents no default, and reasoning models spend thinking tokens from the same budget.
- **No `models` list.** On AICredits that list turns on fallback to *other models*, which would make a benchmark row name a model that didn't answer. Fallback between models is the gateway's job (CLAUDE.md §3.1 rule 5). The mapper records the model the response names, not the configured one.

Service-specific extras stay out of this adapter: AICredits' `usage.cost`, `X-AICredits-*` headers, `provider` routing options. If supporting a service ever needs `if service == …` in the mapper, that service gets its own adapter.

## Alternatives considered
| Option | Pros | Cons | Why rejected |
|---|---|---|---|
| `AiCreditsLlmProvider` (per company) | Can use AICredits' cost field and routing options | Same JSON copied for OpenAI, OpenRouter, Ollama later | Duplication is certain, not speculative (PLAN §7.2) |
| Reuse `GeminiLlmProvider` pointed at AICredits' Gemini endpoint | No code at all | Logs say `provider=gemini` while Claude answers through AICredits; error envelope differs; untested | Misleading in benchmark results |
| Anthropic `/v1/messages` format | Claude gets every native parameter; cost in INR for non-Claude models | Less reusable outside Anthropic and AICredits; cost not stated for native Claude | The OpenAI format is the documented "most fully featured" one and is reusable |
| Strict `json_schema` response format | The service enforces the schema | Not available for every model behind the router | Prompt schema + gateway validation already covers every model |

## Consequences
- ➕ New models through AICredits, and later OpenAI or Ollama, are config only (§3.1 rule 7).
- ➕ Logs and `meta.model` show the model that really answered.
- ➖ Cost is reported as 0. AICredits returns `usage.cost` in INR, but `LlmUsage.cost_micros` has no currency code (CLAUDE.md §6: money = micro-units + currency). Known issue #8.
- ➖ AICredits repairs malformed JSON before returning it in JSON mode ("response healing", no documented way to turn it off). Through AICredits, our schema-retry rate can look better than the model's raw output really is. The benchmark should note the route a model was reached by.
- ➖ AICredits may serve the same model from a different upstream (for example Bedrock instead of Anthropic; `provider.allow_fallbacks` defaults to true). The model stays the same; latency may vary.
- ➖ The same status code means different things on different services: 503 is a temporary overload on Google but "no provider for this model" on AICredits. Any retry logic (known issue #9) has to decide per service, not per status code.
- Privacy: AICredits keeps prompts and answers for 7 days and says it doesn't train on them. It has no SOC 2 / ISO certification, and its docs don't name the operating company. Lab data only (README).
- Revisit if a second OpenAI-compatible service needs special-casing in the mapper, or when `LlmUsage` gets a currency.
