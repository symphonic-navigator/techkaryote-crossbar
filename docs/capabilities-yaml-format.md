# capabilities.yaml format reference

Each upstream module owns a `capabilities.yaml` describing its curated catalogue. The file is loaded at startup by `crossbar.core.capability.load_capabilities_yaml`.

## Top-level fields

| Key | Type | Notes |
| --- | --- | --- |
| `schema_version` | string | currently `"1"` |
| `upstream` | string | upstream identifier (e.g. `anthropic`) |
| `last_verified` | date | ISO date of last manual verification |
| `source` | URL | authoritative reference for the data |
| `models` | array | list of model entries |

## Per-model fields

| Key | Notes |
| --- | --- |
| `model` | upstream's model identifier |
| `display_name` | human-readable name |
| `status` | `stable` / `preview` / `deprecated` |
| `context.window_tokens` | total context window in tokens |
| `context.max_output_tokens` | maximum output tokens per response |
| `streaming` | bool |
| `tools.supported` | bool |
| `tools.parallel` | bool |
| `tools.streaming_tool_calls` | bool |
| `tools.tool_choice_modes` | subset of `[auto, none, required, specific]` |
| `reasoning.supported` | bool |
| `reasoning.effort_levels` | `null` or subset of `[low, medium, high]` |
| `reasoning.thinking_visible` | bool — if true, the upstream streams thinking deltas |
| `reasoning.thinking_budget_tokens` | bool — supports token budget control |
| `caching.mode` | `none` / `implicit` / `explicit` |
| `caching.num_cache_breakpoints` | int (for explicit mode) |
| `caching.cache_breakpoint_ttl_options` | list of TTL strings (e.g. `["5m", "1h"]`) |
| `built_in_tools.<name>.supported` | bool |
| `multimodal_input.<modality>.supported` | bool |
| `multimodal_input.<modality>.formats` | list of formats |
| `structured_output.json_mode` / `json_schema` | bool |
| `privacy.level` | `none` / `gdpr` / `zdr` / `tee` |
| `censorship.extra_layer` | bool |
| `pricing.currency` | `USD` |
| `pricing.unit` | `per_million_tokens` |
| `pricing.tiers[].condition` | dict like `{context_tokens: {lt|lte|gt|gte: N}}` |
| `pricing.tiers[].rates` | `input`, `output`, `cache_read`, `cache_write_<ttl>`, `reasoning` |
| `pricing.per_call_fees` | `{ <fee_name>: <usd_amount> }` |

The crossbar derives `slug = "<upstream>:<model>"` automatically; do not set it explicitly.

## Updating

- Always update `last_verified` when revising data.
- For pricing changes, the diff alone is the review artefact — no code changes should be needed.
