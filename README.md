# techkaryote-crossbar

A Rosetta-Stone-style unified surface for generative AI. The crossbar exposes one canonical wire shape and translates per-upstream dialects (caching, reasoning, tool calling, pricing, error formats) honestly, without lying or hiding behaviour.

See `docs/superpowers/specs/2026-05-16-techkaryote-crossbar-design.md` for the full design.

## Status

Phase 1 work in progress. Plan 1 ships the core scaffolding plus the **Anthropic** upstream with three curated models:

- `anthropic:claude-haiku-4-5`
- `anthropic:claude-sonnet-4-6`
- `anthropic:claude-opus-4-7`

## Prerequisites

- Python ≥ 3.12
- [uv](https://docs.astral.sh/uv/)
- (optional) [direnv](https://direnv.net/) — an `.envrc` is provided

## Setup

```bash
git clone <repo>
cd techkaryote-crossbar
cp .env.example .env
uv sync
```

## Run

```bash
./start-backend.sh
```

The crossbar listens on `http://0.0.0.0:8000`.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `CROSSBAR_LOG_LEVEL` | `INFO` | log verbosity |
| `CROSSBAR_DEBUG_LOG_CONTENT` | `0` | when `1`, includes request/response content in logs. **Never enable in production.** |
| `CROSSBAR_CORS_ORIGINS` | `*` | comma-separated list of allowed origins |
| `CROSSBAR_UPSTREAM_TIMEOUT` | `300` | upstream HTTP timeout in seconds |
| `CROSSBAR_PROBE_CACHE_TTL` | `60` | probe-result cache TTL in seconds (`0` disables Redis caching) |
| `REDIS_URL` | unset | optional Redis URL for probe caching |

## Endpoints

- `GET /health` — liveness check
- `POST /v1/discovery` — returns the capability matrix filtered to keys you supply
- `WS /v1/chat` — single-shot chat execution (one connection = one request)
- `GET /metrics` — Prometheus metrics

## capabilities.yaml

Each upstream module owns a `capabilities.yaml` declaring its curated models, capabilities and pricing. See `docs/capabilities-yaml-format.md` for the full reference.

## Tests

```bash
uv run pytest                                          # unit tests
RUN_INTEGRATION_TESTS=1 ANTHROPIC_API_KEY=sk-ant-... \
  uv run pytest tests/integration                      # live integration tests
```

## Licence

GPL-3.0. See `LICENSE`.
