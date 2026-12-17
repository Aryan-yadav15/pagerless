# gemini fixtures

- `success.json`: recorded from `gemini-3.5-flash-lite` via `generateContent` with `responseMimeType: application/json` on 2026-12-17. The opaque `thoughtSignature` is replaced with `"trimmed"`; the mapper ignores it.
- `*.synthetic.json`: hand-written in the same shape for cases a real call can't produce on demand: a thought part plus thinking tokens, a blocked prompt, and an answer cut off at `MAX_TOKENS`. Re-record when the API's format changes (INCIDENTS watch-list).
