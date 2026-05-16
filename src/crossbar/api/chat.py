"""Chat WebSocket endpoint."""

from __future__ import annotations

import time

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from crossbar.core.capability import CapabilityPoint
from crossbar.core.errors import build_error
from crossbar.core.types import ChatRequest, ErrorEvent, TextDeltaEvent, UsageEvent
from crossbar.core.validation import UnsupportedCapability, validate_request
from crossbar.observability.metrics import (
    CACHE_READ_TOKENS,
    CACHE_WRITE_TOKENS,
    ERRORS_TOTAL,
    INPUT_TOKENS,
    OUTPUT_TOKENS,
    REASONING_TOKENS,
    REQUEST_DURATION,
    REQUESTS_TOTAL,
    TOKENS_PER_SECOND,
    TTFT,
)
from crossbar.upstreams.registry import AdapterNotFound, AdapterRegistry

router = APIRouter(prefix="/v1")


@router.websocket("/chat")
async def chat(ws: WebSocket) -> None:
    await ws.accept()
    registry: AdapterRegistry = ws.app.state.registry

    try:
        raw = await ws.receive_json()
    except (WebSocketDisconnect, ValueError):
        await ws.close()
        return

    try:
        request = ChatRequest.model_validate(raw)
    except ValidationError as exc:
        REQUESTS_TOTAL.labels(upstream="unknown", model="unknown", status="error").inc()
        ERRORS_TOTAL.labels(
            upstream="unknown", model="unknown", category="unsupported_capability"
        ).inc()
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"invalid request: {exc.errors()}",
            ).model_dump(exclude_none=True)
        )
        await ws.close()
        return

    try:
        adapter = registry.get(request.upstream)
    except AdapterNotFound:
        REQUESTS_TOTAL.labels(
            upstream=request.upstream, model=request.model, status="error"
        ).inc()
        ERRORS_TOTAL.labels(
            upstream=request.upstream, model=request.model, category="unsupported_capability"
        ).inc()
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"unknown upstream '{request.upstream}'",
            ).model_dump(exclude_none=True)
        )
        await ws.close()
        return

    point = _find_point(adapter.static_capabilities(), request.upstream, request.model)
    if point is None:
        REQUESTS_TOTAL.labels(
            upstream=request.upstream, model=request.model, status="error"
        ).inc()
        ERRORS_TOTAL.labels(
            upstream=request.upstream, model=request.model, category="unsupported_capability"
        ).inc()
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"({request.upstream}, {request.model}) is not in the catalogue",
            ).model_dump(exclude_none=True)
        )
        await ws.close()
        return

    try:
        validate_request(request, point)
    except UnsupportedCapability as exc:
        REQUESTS_TOTAL.labels(
            upstream=request.upstream, model=request.model, status="error"
        ).inc()
        ERRORS_TOTAL.labels(
            upstream=request.upstream, model=request.model, category="unsupported_capability"
        ).inc()
        await ws.send_json(
            build_error(
                category="unsupported_capability", message=exc.message
            ).model_dump(exclude_none=True)
        )
        await ws.close()
        return

    api_key = request.keys[request.upstream]
    labels = {"upstream": request.upstream, "model": request.model}
    started = time.perf_counter()
    first_token_at: float | None = None
    final_status = "ok"

    try:
        async for event in adapter.execute_chat(request, point, api_key):
            if isinstance(event, TextDeltaEvent) and first_token_at is None:
                first_token_at = time.perf_counter()
                TTFT.labels(**labels).observe(first_token_at - started)
            if isinstance(event, UsageEvent):
                INPUT_TOKENS.labels(**labels).inc(event.input_tokens)
                OUTPUT_TOKENS.labels(**labels).inc(event.output_tokens)
                REASONING_TOKENS.labels(**labels).inc(event.reasoning_tokens)
                CACHE_READ_TOKENS.labels(**labels).inc(event.cache_read_tokens)
                for ttl, n in event.cache_write_tokens.items():
                    CACHE_WRITE_TOKENS.labels(
                        upstream=request.upstream, model=request.model, ttl=ttl
                    ).inc(n)
                gen_seconds = time.perf_counter() - (first_token_at or started)
                if gen_seconds > 0 and event.output_tokens > 0:
                    TOKENS_PER_SECOND.labels(**labels).observe(event.output_tokens / gen_seconds)
            if isinstance(event, ErrorEvent):
                final_status = "error"
                ERRORS_TOTAL.labels(
                    upstream=request.upstream,
                    model=request.model,
                    category=event.category,
                ).inc()
            await ws.send_json(event.model_dump(exclude_none=True))
    except WebSocketDisconnect:
        final_status = "error"
        return
    except Exception as exc:  # noqa: BLE001
        final_status = "error"
        ERRORS_TOTAL.labels(
            upstream=request.upstream,
            model=request.model,
            category="translation_error",
        ).inc()
        await ws.send_json(
            build_error(category="translation_error", message=str(exc)).model_dump(exclude_none=True)
        )
    finally:
        REQUEST_DURATION.labels(**labels).observe(time.perf_counter() - started)
        REQUESTS_TOTAL.labels(
            upstream=request.upstream, model=request.model, status=final_status
        ).inc()
        await ws.close()


def _find_point(
    points: list[CapabilityPoint], upstream: str, model: str
) -> CapabilityPoint | None:
    for point in points:
        if point.upstream == upstream and point.model == model:
            return point
    return None
