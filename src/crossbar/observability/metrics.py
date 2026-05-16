"""Prometheus metrics registries and helpers."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

REGISTRY = CollectorRegistry(auto_describe=True)

REQUESTS_TOTAL = Counter(
    "crossbar_requests_total",
    "Total chat requests handled.",
    labelnames=("upstream", "model", "status"),
    registry=REGISTRY,
)

REQUEST_DURATION = Histogram(
    "crossbar_request_duration_seconds",
    "Total chat request duration in seconds.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

TTFT = Histogram(
    "crossbar_ttft_seconds",
    "Time to first content token in seconds.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

TOKENS_PER_SECOND = Histogram(
    "crossbar_tokens_per_second",
    "Output tokens per second during generation.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

INPUT_TOKENS = Counter(
    "crossbar_input_tokens_total",
    "Input tokens billed.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

OUTPUT_TOKENS = Counter(
    "crossbar_output_tokens_total",
    "Output tokens billed.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

REASONING_TOKENS = Counter(
    "crossbar_reasoning_tokens_total",
    "Reasoning tokens billed.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

CACHE_READ_TOKENS = Counter(
    "crossbar_cache_read_tokens_total",
    "Cache-read tokens.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

CACHE_WRITE_TOKENS = Counter(
    "crossbar_cache_write_tokens_total",
    "Cache-write tokens, labelled by TTL.",
    labelnames=("upstream", "model", "ttl"),
    registry=REGISTRY,
)

ERRORS_TOTAL = Counter(
    "crossbar_errors_total",
    "Errors emitted, labelled by category.",
    labelnames=("upstream", "model", "category"),
    registry=REGISTRY,
)

PROBE_DURATION = Histogram(
    "crossbar_upstream_probe_duration_seconds",
    "Probe-call latency by upstream.",
    labelnames=("upstream",),
    registry=REGISTRY,
)


def render_metrics() -> tuple[bytes, str]:
    return generate_latest(REGISTRY), "text/plain; version=0.0.4; charset=utf-8"
