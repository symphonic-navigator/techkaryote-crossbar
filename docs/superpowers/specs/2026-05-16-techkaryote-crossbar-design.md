# Techkaryote Crossbar — Design Specification

**Date:** 2026-05-16
**Status:** Draft for review

---

## 1. Motivation

### 1.1 The Problem

The phrase "OpenAI-compatible API" has, in practice, become a misnomer. Once one moves beyond trivial chat completions, every upstream provider exposes its own dialect of reasoning effort, tool calling, streaming behaviour, content caching, usage reporting, billing, error semantics, and capability boundaries. Real applications that wish to address multiple upstreams uniformly find themselves accumulating a sprawling bestiary of per-upstream code paths, silent capability degradations, and runtime guesswork — exactly the situation the "OpenAI-compatible" promise was meant to eliminate.

This problem is structural, not incidental: the OpenAI surface was designed for OpenAI's models. Bolting other providers' features onto it produces, at best, a lowest-common-denominator subset; at worst, a hidden source of behavioural surprise.

### 1.2 The Vision

Techkaryote Crossbar is a *Rosetta Stone* for generative AI: a single canonical surface that exposes the full capability vocabulary of each curated `(model × upstream)` point, translating to and from each upstream's native form without lying, hiding, or papering over difference.

The crossbar is deliberately small in scope. It performs two functions and nothing more:

1. **Discovery** — given a set of upstream API keys, report which `(model × upstream)` points are reachable and what each one can actually do.
2. **Execution** — given an explicit `(model × upstream)` target, translate a canonical request into the upstream's native form, return the upstream's response stream translated back into canonical events.

There is no routing, no fallback, no aggregation, no orchestration, no business logic. The crossbar is a translator, not a router.

### 1.3 The Two-Axes Model

We treat each generative-AI offering as a point on a two-dimensional plane:

- **Real axis:** the model (`claude-sonnet-4-6`, `grok-4`, `glm-4.6`, …)
- **Imaginary axis:** the upstream provider (`anthropic`, `xai`, `ollama-cloud`, `tensorix`, …)

The same model may exist at multiple upstreams with measurably different behaviour, pricing, privacy posture, or censorship layer. Each `(model, upstream)` tuple is therefore a *distinct point* with its own capability matrix.

| Model \ Upstream | Anthropic | xAI | Ollama Cloud | Tensorix |
|---|---|---|---|---|
| claude-sonnet-4-6 | ● | | | |
| grok-4 | | ● | | |
| glm-4.6 | | | ● | ● |
| gpt-oss-120b | | | ● | ● |

Clients filter the plane to find points matching their requirements (cost, privacy, censorship posture, capability set); the crossbar provides the data and the translation, never the selection.

---

## 2. Scope and Phasing

### 2.1 Phase 1 (this specification)

- LLM chat completions
- Built-in web tools (`web_search`, `web_fetch`) declared as **capabilities** of points; not executed by the crossbar
- Optional `/v1/me` endpoint for upstream account/billing information, where the upstream supports it

### 2.2 Phase 2 (later)

- Embeddings

### 2.3 Phase 3 (later)

- Text-to-speech (TTS)
- Speech-to-text (STT)
- Text-to-image (TTI)
- Image-to-image (ITI)

The capability-matrix schema and adapter abstraction are designed to extend cleanly to these modalities without breaking Phase 1.

---

## 3. Architectural Principles (binding)

These principles are not negotiable design choices — they are the load-bearing decisions that the entire system rests on. Any future change here requires re-specification.

1. **Stateless.** The crossbar holds no persistent state. API keys arrive per request and are never stored. Redis may be used as a short-TTL operational cache (e.g. for probe results) but the crossbar must function correctly without Redis.
2. **Two surfaces only.** Discovery and Execution. Plus an optional `/v1/probe` for explicit key testing and an optional `/v1/me` for upstream account information.
3. **No routing, no fallback, no aggregation, no orchestration.** A request targets exactly one `(upstream, model)` point and produces exactly one output stream.
4. **Frontend-direct.** The crossbar is itself the backend; it is designed to be addressed directly from browser frontends, CLIs, and other clients without an intervening "inference runner" layer.
5. **Client does all filtering.** The crossbar surfaces capabilities; the client decides.
6. **Capabilities, not tools.** The crossbar declares which built-in tools an upstream supports but never executes them itself. Client-side tools are passed through to the upstream as tool specifications; the client also executes them.
7. **Curated shortlist, not catch-all.** Models are added by deliberate decision, not automated enumeration. Maintenance burden is accepted as the price of quality.
8. **Native canonical shape only.** The crossbar's wire surface is its own canonical design. No OpenAI-compatibility shim, now or in the future.
9. **Honest translation.** When an upstream's behaviour cannot be expressed in the canonical vocabulary, we extend the vocabulary; we never hide behaviour or lie about it.

---

## 4. Transport, Authentication, Privacy Posture

### 4.1 Transports

- **HTTP** for Discovery, Probe, and Me (single request/response semantics).
- **WebSocket** for Execution. One WS connection serves exactly one request. The connection lifecycle is: open → send single request message → receive event stream → connection closed by server on `done` or `error`.

WS was chosen because chat execution is fundamentally a bidirectional stream (server pushes deltas and events; client may need to cancel by closing the connection). Server-Sent Events would suffice for one direction; WS is preferred for symmetry and because browser clients can set the request body in the first message (they cannot set custom HTTP headers on EventSource).

The "one WS = one request" model was chosen over a multiplexed long-lived connection because:

- Handshake overhead is negligible compared to model inference time (typically seconds to minutes per call).
- It keeps the crossbar's per-connection state confined to a single in-flight operation.
- It avoids inventing a per-call correlation sub-protocol.
- It makes cancellation trivial (`ws.close()`).

### 4.2 Authentication

The crossbar has **no authentication of its own**. All authorisation happens at the upstream level via the upstream's API key.

API keys are sent **in the request body**, never in HTTP headers or connection-level metadata:

- **Discovery request body**: `{ "keys": { "<upstream>": "<api_key>", ... } }`
- **Execution request message**: `{ "keys": { "<upstream>": "<api_key>" }, ... }`

This shape is uniform across endpoints and is browser-WebSocket-friendly (browser WS APIs cannot set custom headers on the connection).

The crossbar may be deployed publicly without further authentication. Operators who require gated access deploy the crossbar internally on a private network.

### 4.3 CORS

CORS configuration is a first-class concern. Allowed origins are configurable per deployment; the default for a public deployment is permissive (`*`) on the assumption that the public crossbar is by design open to any frontend, with the upstream API key being the only credential of value.

### 4.4 Privacy Posture

- **No request or response content is logged** by default. This includes message content, system prompts, tool definitions, tool call inputs, tool result content, response text, and reasoning text.
- Logging of content may be enabled via an explicit environment variable (`CROSSBAR_DEBUG_LOG_CONTENT=1`) for local development only. This must never be enabled in production deployments.
- API keys are **never** logged under any setting.
- The crossbar surfaces `privacy.level` as a capability per point (`none | gdpr | zdr | tee`), classifying the upstream's privacy guarantees for that model. This is a documented, manually verified classification.

### 4.5 Censorship Posture

- The crossbar surfaces `censorship.extra_layer: bool` as a capability per point, indicating whether the upstream applies content filtering beyond what the underlying model would produce on its own.
- This is a separate axis from privacy. Privacy concerns data handling; censorship concerns output gating.

---

## 5. The Capability Matrix

The capability matrix is the central data structure of the crossbar. Each `(upstream, model)` point is described by exactly one capability object. The matrix is the *source of truth*: it doubles as both the API documentation for clients and the validation schema for incoming execution requests.

### 5.1 Schema (example: Claude Sonnet 4.6 via Anthropic)

```json
{
  "upstream": "anthropic",
  "model": "claude-sonnet-4-6",
  "slug": "anthropic:claude-sonnet-4-6",
  "display_name": "Claude Sonnet 4.6 (Anthropic direct)",
  "status": "stable",
  "modality": "chat",

  "context": {
    "window_tokens": 1000000,
    "max_output_tokens": 64000
  },

  "streaming": true,

  "tools": {
    "supported": true,
    "parallel": true,
    "streaming_tool_calls": true,
    "tool_choice_modes": ["auto", "none", "required", "specific"]
  },

  "reasoning": {
    "supported": true,
    "effort_levels": null,
    "thinking_visible": true,
    "thinking_budget_tokens": true
  },

  "caching": {
    "mode": "explicit",
    "num_cache_breakpoints": 4,
    "cache_breakpoint_ttl_options": ["5m", "1h"]
  },

  "built_in_tools": {
    "web_search":      { "supported": true },
    "web_fetch":       { "supported": true },
    "code_interpreter":{ "supported": false }
  },

  "multimodal_input": {
    "images":    { "supported": true,  "formats": ["jpeg", "png", "gif", "webp"] },
    "audio":     { "supported": false },
    "documents": { "supported": true,  "formats": ["pdf"] }
  },

  "structured_output": {
    "json_mode": false,
    "json_schema": false
  },

  "privacy": {
    "level": "zdr",
    "notes": "Anthropic ZDR for enterprise; standard for consumer."
  },

  "censorship": {
    "extra_layer": false,
    "notes": null
  },

  "pricing": {
    "currency": "USD",
    "unit": "per_million_tokens",
    "tiers": [
      {
        "condition": { "context_tokens": { "lt": 200000 } },
        "rates": {
          "input":          3.0,
          "output":        15.0,
          "cache_read":     0.30,
          "cache_write_5m": 3.75,
          "cache_write_1h": 6.0
        }
      },
      {
        "condition": { "context_tokens": { "gte": 200000 } },
        "rates": {
          "input":          6.0,
          "output":        22.5,
          "cache_read":     0.60,
          "cache_write_5m": 7.50,
          "cache_write_1h": 12.0
        }
      }
    ],
    "per_call_fees": {
      "built_in_web_search": 0.01
    }
  }
}
```

### 5.2 Schema Conventions

- **All capabilities are negatable.** `null`, `false`, or `"none"` are first-class values and may be filtered upon by clients (`tools.supported == false` is as queryable as `== true`).
- **Vocabulary is enum-based, never free-text.** `reasoning.effort_levels: ["low", "medium", "high"]` is the canonical client-facing vocabulary; each upstream adapter is responsible for mapping its native dialect onto these exact values. This is what eliminates the "wire-shape guessing" the project exists to abolish.
- **`null` is semantically distinct from `false`.** `effort_levels: null` means "reasoning is supported but does not expose discrete effort levels" (the Anthropic case: binary `thinking on/off` plus a token budget). `reasoning.supported: false` means reasoning is not supported at all.
- **Structures, not flat booleans**, wherever sub-properties might be added later. We accept some verbosity now to avoid breaking changes in Phase 2 and Phase 3.
- **Privacy and censorship are separate fields.** They measure different axes and must not be conflated into a single "freedom score".

### 5.3 Pricing Tiers

The `pricing.tiers` array enumerates conditional rate tables. Each tier carries a `condition` (currently only `context_tokens: { lt | gte | lte | gt: N }` is defined; other conditions may be added) and a `rates` object.

Rates are denominated in USD per million tokens. The `currency` field is always `"USD"`; we do not currently support other denominations because even EU-based upstreams (Tensorix included) quote in USD.

`per_call_fees` is a flat map of named fees to USD amounts, used for built-in tool surcharges (e.g. per-call fees for `web_search`).

### 5.4 Schema Versioning

Discovery responses carry a top-level `schema_version: "1"` field. Schema evolutions that add fields are non-breaking and do not bump the version; removals or semantic changes do.

---

## 6. API Surface

### 6.1 Discovery — `POST /v1/discovery`

Returns the capability matrix filtered to points reachable with the supplied API keys.

**Request body:**

```json
{
  "keys": {
    "anthropic":  "sk-ant-...",
    "xai":        "xai-...",
    "ollama-cloud": "...",
    "tensorix":   "..."
  }
}
```

**Response body:**

```json
{
  "schema_version": "1",
  "upstreams": [
    {
      "upstream": "anthropic",
      "status": "ok",
      "points": [ /* capability objects */ ]
    },
    {
      "upstream": "xai",
      "status": "auth_failed",
      "points": []
    }
  ]
}
```

**Status values** (per upstream): `ok | auth_failed | unreachable | rate_limited | unknown_error`.

Failed upstreams are *reported*, not silently dropped. Clients can surface "your xAI key is invalid" feedback to users.

The discovery call probes each upstream in parallel using the supplied key. Probe results are cached in Redis (when available) keyed on `(upstream, sha256(key))` with a short TTL (default: 60 seconds, configurable).

### 6.2 Execution — `WS /v1/chat`

Client opens a WebSocket connection, sends exactly one request message, receives a stream of events, and the server closes the connection upon `done` or `error`.

**Request message:**

```json
{
  "type": "request",
  "upstream": "anthropic",
  "model": "claude-sonnet-4-6",
  "keys": {
    "anthropic": "sk-ant-..."
  },

  "system": "You are a concise assistant.",

  "messages": [
    { "role": "user",      "content": [ { "type": "text", "text": "Hallo!" } ] },
    { "role": "assistant", "content": [ { "type": "text", "text": "Hi!"    } ] },
    { "role": "user",      "content": [ { "type": "text", "text": "Wie ist das Wetter in Wien?" } ] }
  ],

  "tools": [
    {
      "name": "get_weather",
      "description": "Get current weather for a location.",
      "input_schema": {
        "type": "object",
        "properties": { "location": { "type": "string" } },
        "required": ["location"]
      }
    }
  ],
  "tool_choice": "auto",

  "built_in_tools": {
    "web_search": { "enabled": false },
    "web_fetch":  { "enabled": false }
  },

  "reasoning": { "effort": "medium" },

  "cache_breakpoints": [
    { "after_message_index": 1, "ttl": "5m" }
  ],

  "max_output_tokens": 4096,
  "temperature": 0.7,
  "stop": null
}
```

**Request shape decisions:**

- `system` is a top-level field, not a pseudo-role in `messages`. System prompts are conceptually distinct; adapters translate to upstream-native form (e.g. system-role in the messages array for OpenAI-style upstreams).
- Message content is **always** an array of typed content blocks (`text`, `image`, `tool_use`, `tool_result`), never a bare string. This is uniform across all message types and modality-extensible.
- Tools follow the Anthropic shape (`name`, `description`, `input_schema`). The schema is raw JSON Schema. Adapters translate to OpenAI's `function.parameters` form, etc.
- `tool_choice` is one of `"auto" | "none" | "required" | "<specific tool name>"`. The capability matrix declares which modes a given point supports.
- `built_in_tools` is a separate field from client `tools`. It enables upstream-side tools (the upstream itself executes the search / fetch). Client-side `tools` are tools the client implements and executes.
- `cache_breakpoints` is a top-level field, addressing positions by `after_message_index`. Adapters with `caching.mode == "explicit"` translate to the upstream's marker syntax (e.g. Anthropic `cache_control`). Adapters with `caching.mode` of `"implicit"` or `"none"` ignore the field silently (see §7.5).
- Exactly one output is produced per request. There is no `n` parameter and no orchestration of variants. Clients wanting variants issue multiple calls.

### 6.3 Stream Events

The server emits a sequence of typed events. Every event is a discrete WS text frame containing JSON.

```json
{ "type": "start", "request_id": "req_a1b2c3" }

{ "type": "text.delta", "text": "Das Wetter " }
{ "type": "text.delta", "text": "in Wien ist " }

{ "type": "thinking.delta", "text": "User asks weather; I should call the tool..." }

{ "type": "tool_call.start", "id": "tc_x9", "name": "get_weather" }
{ "type": "tool_call.input.delta", "id": "tc_x9", "delta": "{\"location\":" }
{ "type": "tool_call.input.delta", "id": "tc_x9", "delta": " \"Wien\"}" }
{ "type": "tool_call.complete", "id": "tc_x9", "input": { "location": "Wien" } }

{
  "type": "usage",
  "input_tokens": 412,
  "output_tokens": 87,
  "reasoning_tokens": 0,
  "cache_read_tokens": 0,
  "cache_write_tokens": { "5m": 200, "1h": 0 },
  "per_call_fees": {}
}

{ "type": "done", "stop_reason": "tool_use" }
```

**Event types:**

| Event | Payload | Notes |
|---|---|---|
| `start` | `request_id` | First event, always emitted |
| `text.delta` | `text` | Output text chunk |
| `thinking.delta` | `text` | Reasoning text chunk; emitted only if `reasoning.thinking_visible` |
| `tool_call.start` | `id`, `name` | Beginning of a tool call |
| `tool_call.input.delta` | `id`, `delta` | Tool input streamed as JSON-text deltas; emitted only if `tools.streaming_tool_calls` |
| `tool_call.complete` | `id`, `input` | Final parsed tool input |
| `built_in_tool_call.*` | upstream-side tool execution events (search hits, fetched URLs, etc.). Each built-in tool defines its own event sub-types following the same `start`/`delta`/`complete` triplet pattern (e.g. `built_in_tool_call.web_search.start`, `built_in_tool_call.web_search.result`). Per-tool event schemas are documented alongside each built-in tool when implemented. |
| `usage` | see below | Emitted exactly once, near the end |
| `done` | `stop_reason` | Final event before connection closes |
| `error` | see §8 | Replaces `done` on failure |

**Stop reasons:** `stop | max_tokens | tool_use | content_filtered | error`.

**`thinking.delta` and `text.delta` are parallel channels.** They may interleave. Clients should render them in distinct UI lanes. This is important for upstreams supporting *interleaved thinking* (reasoning interspersed with response text).

**Cache event signalling.** Cache hits and writes are reported through `usage`'s `cache_read_tokens` and `cache_write_tokens` fields. There is no separate cache-status event.

### 6.4 Probe — `POST /v1/probe` (optional Phase 1)

Same request body as Discovery; identical response shape but with an empty `points` array per upstream. Used to check that keys are valid without fetching the full capability matrix. Useful for client-side "test your keys" UIs.

### 6.5 Me — `POST /v1/me` (optional Phase 1, where sensible)

Request body identical to Discovery. The response normalises upstream-account information (balance, credits remaining, usage-to-date) where the upstream exposes such an endpoint. Upstreams without such an endpoint return `status: "unsupported"` and an empty payload.

**Response wrapper (fixed):**

```json
{
  "schema_version": "1",
  "upstreams": [
    {
      "upstream": "anthropic",
      "status": "unsupported",
      "account": null
    },
    {
      "upstream": "xai",
      "status": "ok",
      "account": {
        "balance_usd": 12.34,
        "credits_remaining": null,
        "billing_period_end": "2026-06-01T00:00:00Z",
        "raw": { /* opaque, upstream-specific */ }
      }
    }
  ]
}
```

The `account` object's normalised fields (`balance_usd`, `credits_remaining`, `billing_period_end`) are best-effort: each adapter populates whatever subset the upstream exposes, and leaves the remainder `null`. The `raw` field is an opaque pass-through for debugging, not part of the contract.

Status values match those of Discovery, with the addition of `unsupported` for upstreams that have no account endpoint at all.

---

## 7. Wire-Shape Details

### 7.1 Message Content Blocks

```
text         : { "type": "text", "text": "..." }
image        : { "type": "image", "source": { "format": "jpeg", "data_base64": "..." } }
tool_use     : { "type": "tool_use", "id": "tc_...", "name": "...", "input": { ... } }
tool_result  : { "type": "tool_result", "tool_use_id": "tc_...",
                 "content": [ { "type": "text", "text": "..." } ],
                 "is_error": false }
```

`tool_result` content is itself an array of content blocks, mirroring the recursive shape used by Anthropic. Adapters serialise to upstream form as needed.

### 7.2 Reasoning Field

```
"reasoning": { "effort": "low" | "medium" | "high" }
"reasoning": { "budget_tokens": 4096 }
"reasoning": { "effort": "medium", "budget_tokens": 4096 }
```

Which sub-fields are honoured depends on the point's `reasoning` capability. `effort` maps to discrete-level reasoning models (e.g. OpenAI o-series); `budget_tokens` maps to token-budget-based reasoning models (Anthropic). Both may be set; the adapter picks whichever applies to its upstream.

### 7.3 Cache Breakpoints

```
"cache_breakpoints": [
  { "after_message_index": 1, "ttl": "5m" },
  { "after_message_index": 5, "ttl": "1h" }
]
```

For `caching.mode == "explicit"`: adapter inserts upstream-native cache markers at the corresponding positions. For `caching.mode == "implicit"` or `"none"`: silently ignored (see §7.5). Maximum effective breakpoints per request equals `caching.num_cache_breakpoints`; if the client supplies more, the *latest* (highest `after_message_index`) extras are dropped and the earliest are kept. Rationale: stable prefix content benefits most from long-lived caching; trailing fluctuating content benefits least.

### 7.4 Tool Specifications and Tool Choice

Tools use the Anthropic shape because it is the closest mapping to raw JSON Schema and avoids OpenAI's awkward `function.parameters` nesting. Adapters translate to upstream form.

`tool_choice`:

- `"auto"` — model decides whether to call tools
- `"none"` — model must not call tools
- `"required"` — model must call at least one tool
- `"<tool_name>"` — model must call this specific tool

Capability matrix declares which modes are honoured by `tools.tool_choice_modes`.

**Tool-call round-trips.** Because a WS connection serves exactly one request, multi-turn tool flows are realised by repeated execution calls: the client receives `tool_call.complete` and a `done` event with `stop_reason: "tool_use"`, executes the tool locally, then opens a new WS connection with a request whose `messages` array includes the new assistant turn (with the `tool_use` content block) and a new user turn carrying the `tool_result` content block. This is consistent with the stateless principle: the crossbar holds no conversation state between calls.

### 7.5 Validation Policy

Before forwarding a request to the upstream, the crossbar validates the request against the capability matrix for the target point.

**Hard reject (returns `error` with category `unsupported_capability`):**

- `tools` is set, but `tools.supported == false`
- `tool_choice == "required"` but `"required"` is not in `tool_choice_modes`
- `reasoning.effort` is set to a value not in `effort_levels`
- `reasoning` is set, but `reasoning.supported == false`
- `built_in_tools.<name>.enabled == true`, but `built_in_tools.<name>.supported == false`
- Any known field whose value falls outside the declared vocabulary for that point
- An image/audio/document content block in a message, but the corresponding `multimodal_input` capability is `false`
- `max_output_tokens` exceeds `context.max_output_tokens`
- `keys` does not contain exactly one entry, and that one entry's key is not equal to the request's `upstream` field. The execution request targets exactly one point and must carry exactly that point's key — additional keys would be silently discarded but are rejected to keep the contract explicit.
- The requested `(upstream, model)` is not a known point in the curated catalogue

**Silently ignore (no error, request proceeds):**

- `cache_breakpoints` set when `caching.mode` is `"implicit"` or `"none"`. The rationale: cache-breakpoint placement is a *client convenience* that allows the same request shape to be reused across upstreams with differing cache architectures. Failing here would force clients to write conditional code per upstream, which is exactly what the project exists to eliminate. Other capabilities are user-facing (a user requesting "high reasoning effort" must not silently get medium), so they remain hard rejects.
- Unknown top-level fields. Forward-compatibility: the crossbar's response is to ignore unrecognised fields.

The distinction is: capabilities that affect what the user receives are validated strictly; conveniences that only affect *how* the crossbar internally arranges the request are tolerated.

---

## 8. Error Model

All errors during execution are delivered as a single `error` event, after which the server closes the WS.

```json
{
  "type": "error",
  "category": "rate_limited",
  "message": "Anthropic: rate limit exceeded (tokens per minute).",
  "retry_after_seconds": 30,
  "upstream": {
    "status": 429,
    "body": "{\"error\":{...}}"
  }
}
```

### 8.1 Canonical Categories

| Category | Meaning |
|---|---|
| `auth_failed` | API key invalid, revoked, unauthorised, or scope-restricted |
| `rate_limited` | Upstream quota exceeded (per-minute, per-day, per-token) |
| `context_too_long` | Input exceeds the point's `context.window_tokens` |
| `content_filtered` | Upstream blocked the content (distinct from the `censorship.extra_layer` capability flag, which classifies the upstream's general posture; this category is the actual block event) |
| `unsupported_capability` | Client requested a capability the matrix does not declare for this point |
| `upstream_error` | Catch-all for upstream-side failures with no more specific mapping |
| `translation_error` | The crossbar's adapter failed to translate. **This is our fault**, not the upstream's, and is named honestly. |
| `network_error` | Upstream not reachable |
| `timeout` | Upstream did not respond within timeout |

### 8.2 The `upstream` Block is Opaque

The `upstream` object passes the raw upstream response through for debugging purposes. It is **not part of the contract**: clients may display it in debug views but must not depend on its shape. Adapters populate it best-effort.

### 8.3 `retry_after_seconds`

Where the upstream indicates a retry hint (HTTP `Retry-After`, body field, etc.), the adapter normalises it to seconds. Where no hint is available, the field is omitted.

---

## 9. Usage Normalisation

The `usage` event is emitted exactly once per execution, near the end of the stream (immediately before `done`).

```json
{
  "type": "usage",
  "input_tokens":      412,
  "output_tokens":      87,
  "reasoning_tokens":    0,
  "cache_read_tokens":   0,
  "cache_write_tokens": { "5m": 200, "1h": 0 },
  "per_call_fees":       {}
}
```

### 9.1 Rules

- **Every field is always present**, zero-defaulted where the upstream does not report or the concept does not apply. Clients should not need to perform null checks on usage fields.
- **`reasoning_tokens` is reported separately from `output_tokens`**, even when the upstream combines them in its raw response. The adapter splits where possible; where the upstream provides no split, all output goes to `output_tokens` with `reasoning_tokens: 0` (documented in the adapter's README).
- **`cache_write_tokens` is a map keyed by TTL** because explicit-cache upstreams (Anthropic) charge differently for 5-minute vs. 1-hour write tokens. Implicit-cache upstreams report all cache activity as `cache_read_tokens`; their `cache_write_tokens` map is `{ }` or zero-valued.
- **`per_call_fees`** is a `{ fee_name: usd_amount }` dictionary, denominated in USD. Adapters compute these from the point's pricing table.

### 9.2 Client-Side Cost Computation

Given a `usage` event and the point's `pricing` tier table, the client computes:

```
tier = pricing.tiers[first matching condition against effective_context_tokens]
cost = (input_tokens          * tier.rates.input         / 1_000_000)
     + (output_tokens         * tier.rates.output        / 1_000_000)
     + (reasoning_tokens      * tier.rates.reasoning     / 1_000_000)
     + (cache_read_tokens     * tier.rates.cache_read    / 1_000_000)
     + (cache_write_tokens.5m * tier.rates.cache_write_5m / 1_000_000)
     + (cache_write_tokens.1h * tier.rates.cache_write_1h / 1_000_000)
     + sum(per_call_fees.values())
```

The crossbar itself does not estimate cost. Pre-call estimation is the client's responsibility using the pricing matrix (worst-case at the context-window limit, or based on client-side token counting).

---

## 10. Observability

### 10.1 Logging

- Default: **structured logs containing only metadata** — request ID, upstream, model, timing, error category, token counts, status codes from the upstream.
- Never logged by default: message content, system prompts, tool inputs, tool outputs, response text, reasoning text.
- API keys: never logged under any setting.
- Opt-in for debugging: `CROSSBAR_DEBUG_LOG_CONTENT=1` enables content logging. **Production deployments must leave this disabled.** The README documents this prominently.

### 10.2 Prometheus Metrics

Exported on `/metrics`. Labels: `upstream`, `model`, plus context-specific labels noted below.

| Metric | Type | Labels | Notes |
|---|---|---|---|
| `crossbar_requests_total` | counter | `upstream`, `model`, `status` | `status` ∈ `{ok, error}` |
| `crossbar_request_duration_seconds` | histogram | `upstream`, `model` | Total request duration |
| `crossbar_ttft_seconds` | histogram | `upstream`, `model` | Time-to-first-token |
| `crossbar_tokens_per_second` | histogram | `upstream`, `model` | `output_tokens / generation_seconds` |
| `crossbar_input_tokens_total` | counter | `upstream`, `model` | |
| `crossbar_output_tokens_total` | counter | `upstream`, `model` | |
| `crossbar_reasoning_tokens_total` | counter | `upstream`, `model` | |
| `crossbar_cache_read_tokens_total` | counter | `upstream`, `model` | |
| `crossbar_cache_write_tokens_total` | counter | `upstream`, `model`, `ttl` | |
| `crossbar_errors_total` | counter | `upstream`, `model`, `category` | |
| `crossbar_upstream_probe_duration_seconds` | histogram | `upstream` | Discovery/probe latency |

**Windowing** (e.g. "last hour", "last 30 minutes") is the consumer's responsibility via PromQL (`rate()`, `histogram_quantile()` over `[1h]`, `[30m]`). The crossbar emits raw metrics only; Grafana or equivalent does the rest.

---

## 11. Project Structure

### 11.1 Repository Layout

```
techkaryote-crossbar/
├── pyproject.toml                  # uv-managed
├── README.md                       # incl. reference to capabilities.yaml format
├── LICENSE                         # GPL-3.0
├── .env.example
├── compose.yml                     # crossbar + optional Redis + Prometheus
├── Dockerfile
├── obsidian/                       # vault; state files in .gitignore
│
├── docs/
│   ├── superpowers/specs/
│   │   └── 2026-05-16-techkaryote-crossbar-design.md   (this document)
│   ├── upstreams/                  # one .md per upstream: quirks, gotchas, source URLs
│   ├── inclusion-policy.md         # full inclusion-policy document
│   └── capabilities-yaml-format.md # reference for the per-upstream YAML files
│
├── src/crossbar/
│   ├── main.py                     # FastAPI app factory and lifespan
│   ├── api/
│   │   ├── discovery.py            # POST /v1/discovery
│   │   ├── chat.py                 # WS  /v1/chat
│   │   ├── probe.py                # POST /v1/probe
│   │   └── me.py                   # POST /v1/me
│   ├── core/
│   │   ├── types.py                # pydantic models for the wire shape
│   │   ├── capability.py           # capability matrix dataclasses; YAML loader
│   │   ├── validation.py           # matrix-driven request validation
│   │   ├── usage.py                # usage event helpers
│   │   ├── errors.py               # canonical error categories; mapping helpers
│   │   └── pricing.py              # tier evaluation
│   ├── upstreams/
│   │   ├── base.py                 # UpstreamAdapter ABC
│   │   ├── registry.py             # registered-adapter discovery
│   │   ├── anthropic/
│   │   │   ├── adapter.py
│   │   │   ├── capabilities.yaml
│   │   │   └── README.md
│   │   ├── xai/...
│   │   ├── ollama_cloud/...
│   │   └── tensorix/...
│   ├── observability/
│   │   ├── logging.py              # structured logs (metadata-only by default)
│   │   └── metrics.py              # Prometheus registries
│   └── config.py                   # pydantic-settings (env-driven)
│
└── tests/
    ├── unit/
    │   └── upstreams/<upstream>/
    │       ├── test_translate_request.py
    │       ├── test_translate_stream.py
    │       └── recordings/
    ├── integration/                # against real upstreams, env-gated
    └── conftest.py
```

### 11.2 The `UpstreamAdapter` ABC

Every supported upstream provides exactly one adapter implementing the following interface:

```python
class UpstreamAdapter(ABC):
    upstream_id: ClassVar[str]   # e.g. "anthropic"

    @abstractmethod
    async def probe(self, api_key: str) -> ProbeResult: ...
        # Returns the list of CapabilityPoint reachable with this key, plus a status.
        # Result is cached in Redis (if available) under (upstream, sha256(key)) with short TTL.

    @abstractmethod
    async def execute_chat(
        self,
        request: ChatRequest,
        point: CapabilityPoint,
        api_key: str,
    ) -> AsyncIterator[StreamEvent]: ...
        # Translates the canonical request, calls the upstream, and yields canonical
        # StreamEvents until the stream ends or a translation/upstream error occurs.

    def static_capabilities(self) -> list[CapabilityPoint]: ...
        # Loaded from capabilities.yaml in the adapter's directory.

    @abstractmethod
    async def me(self, api_key: str) -> MeResult | None: ...
        # Returns normalised account info, or None if the upstream offers no such endpoint.
```

The adapter's responsibility is narrow: probe, translate request, translate stream, load static data, optionally expose account info. It performs no retries, no fallbacks, no routing.

### 11.3 `capabilities.yaml` Format

Each upstream's adapter directory contains a `capabilities.yaml` that declares all curated models for that upstream:

```yaml
schema_version: "1"
upstream: anthropic
last_verified: 2026-05-16
source: https://docs.anthropic.com/en/docs/about-claude/models
models:
  - model: claude-sonnet-4-6
    display_name: "Claude Sonnet 4.6 (Anthropic direct)"
    status: stable
    context:
      window_tokens: 1000000
      max_output_tokens: 64000
    streaming: true
    tools:
      supported: true
      parallel: true
      streaming_tool_calls: true
      tool_choice_modes: [auto, none, required, specific]
    reasoning:
      supported: true
      effort_levels: null
      thinking_visible: true
      thinking_budget_tokens: true
    caching:
      mode: explicit
      num_cache_breakpoints: 4
      cache_breakpoint_ttl_options: [5m, 1h]
    # ...
    pricing:
      currency: USD
      unit: per_million_tokens
      tiers:
        - condition: { context_tokens: { lt: 200000 } }
          rates: { input: 3.0, output: 15.0, cache_read: 0.30,
                   cache_write_5m: 3.75, cache_write_1h: 6.0 }
        - condition: { context_tokens: { gte: 200000 } }
          rates: { input: 6.0, output: 22.5, cache_read: 0.60,
                   cache_write_5m: 7.50, cache_write_1h: 12.0 }
```

YAML is chosen because:

- It is human-readable, supports comments, and is the natural format for hand-maintained data.
- Updates (especially pricing changes) do not require code changes; they are reviewable as plain data diffs in PRs.
- The crossbar reads YAML at startup; future hot-reload via `SIGHUP` is feasible without re-architecture.

The README references this file format and links to `docs/capabilities-yaml-format.md` for the full field reference.

### 11.4 Configuration

All runtime configuration is read from environment variables via `pydantic-settings`, documented in `.env.example` and the README. Per-upstream toggles allow disabling adapters per deployment.

---

## 12. Testing Strategy

- **Unit tests per adapter** using recorded upstream responses. Each adapter has a `recordings/` directory containing real upstream responses captured once; tests replay them. This avoids burning real tokens on every CI run.
- **Translation snapshot tests** for each adapter: a canonical request goes in, the adapter's translated upstream-form output is compared to a stored snapshot. Drift in either direction fails the test, surfacing accidental adapter changes immediately.
- **Validation tests:** for each capability declared in the YAML files, a test exercises the validator with both a permitted and a prohibited request.
- **Integration tests** against real upstreams. Gated by `RUN_INTEGRATION_TESTS=1`; pulls keys from environment variables. Not run in regular CI; run manually or in a nightly job with proper secrets.

Test framework: `pytest`.

---

## 13. Deployment

- Single FastAPI container served by Uvicorn.
- Redis is an optional sidecar for probe/capability caching. The crossbar runs correctly without Redis (with reduced caching, hence more upstream traffic).
- `compose.yml` defines crossbar + Redis + optional Prometheus services for production-ready deployment.
- Target: Hetzner VPS via `docker compose`. Compose files are kept production-ready.
- Licence: GPL-3.0.

---

## 14. Phase 1 Upstream List

The Phase 1 implementation supports exactly four upstreams, each chosen because it exercises a *distinct* category of translation difficulty:

| Upstream | Why included in Phase 1 |
|---|---|
| **Anthropic** | Exceptional caching (explicit breakpoints with multiple TTLs); test bed for cache-translation logic |
| **xAI** | Pricing tiers by context size; test bed for tiered pricing evaluation |
| **Ollama Cloud** | Increasingly popular; representative of newer hosted open-model platforms |
| **Tensorix** | EU-based provider quoting in USD; representative of regional providers |

### 14.1 Phase 1 Explicit Non-Inclusions

| Upstream | Why deferred |
|---|---|
| **OpenAI** | Will be added later; nothing structurally novel for Phase 1's translation work |
| **OpenRouter** | A large surface in itself; their catalogue is chaotic and requires substantial per-model curation effort. Better tackled after the adapter mechanics are mature. |

---

## 15. Inclusion Policy (summary)

The full policy lives in `docs/inclusion-policy.md`. Summary:

- **Inclusion requires:** active model upstream-side; verified adapter translation; documented privacy classification; documented censorship classification; current pricing data.
- **Bias toward open-source.** Closed-source models are included only when clearly leading in their segment (e.g. the Claude family, top GPT models, Gemini flagships).
- **Removal triggered by:** upstream deprecation; capabilities diverging from curated entry without a corrective update; privacy/censorship classification no longer verifiable.

---

## 16. Out of Scope (binding)

The following are deliberately and permanently excluded:

- **OpenAI-compatibility shim** — now or in any future phase. The native canonical surface is the only surface.
- **Multi-output (`n > 1`)** — clients call multiple times for variants.
- **Routing, fallback, retry** — the crossbar targets exactly one point per request.
- **Tool execution** — the crossbar declares tool capabilities but never executes tools; client-side tools remain a client responsibility.
- **Persistent state** — Redis is an optional ephemeral cache; the crossbar holds no persistent data of any kind.
- **Content logging in production** — debug logging exists for local development only.
- **Crossbar-level authentication** — all authn is via upstream API keys.

---

## 17. Open Items / Future Considerations

The following are non-binding ideas to revisit later:

- Additional authentication schemes (mTLS, OAuth service accounts) if an upstream eventually requires them.
- `SIGHUP`-triggered hot reload of `capabilities.yaml` to avoid restart for data-only updates.
- Phase 2 (embeddings) and Phase 3 (TTS / STT / TTI / ITI) schema extensions.
- Aggregated public capability catalogue (separate from per-key Discovery) for cases where keys are not yet available.
- Tighter `built_in_tool_call.*` event schema once we have implemented translation for a real built-in tool across at least two upstreams.
