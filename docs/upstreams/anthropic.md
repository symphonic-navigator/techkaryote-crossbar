# Anthropic Upstream Notes

**Adapter:** `crossbar.upstreams.anthropic`
**Last verified:** 2026-05-16
**Reference:** https://docs.anthropic.com/en/docs/about-claude/models

## Supported models

- `claude-haiku-4-5`
- `claude-sonnet-4-6` (1 M context tier with elevated pricing above 200 K)
- `claude-opus-4-7`

## Translation notes

- `reasoning.budget_tokens` → `thinking: { type: enabled, budget_tokens: N }`. `reasoning.effort` is **not** mapped because Anthropic's thinking does not expose discrete effort levels; `effort_levels` in the capability matrix is `null`.
- `cache_breakpoints` translate to `cache_control: { type: ephemeral, ttl }` on the last content block of the addressed message.
- `tool_choice == "required"` translates to Anthropic's `{ type: "any" }`.
- Built-in web search adds the `web_search_20250305` tool to the upstream `tools` array.
- `cache_creation_input_tokens` from the upstream `usage` is mapped to `cache_write_tokens["5m"]` by default. (When Anthropic reports TTL-discriminated cache-write usage in future, this mapping will need to be extended.)

## Error mapping

| Anthropic | canonical |
| --- | --- |
| `authentication_error` / HTTP 401 / 403 | `auth_failed` |
| `rate_limit_error` / HTTP 429 | `rate_limited` |
| `invalid_request_error` with "context" or "length" in the message | `context_too_long` |
| `invalid_request_error` (other) | `upstream_error` |
| `overloaded_error` / HTTP 5xx | `upstream_error` |
