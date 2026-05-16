"""Chat WebSocket endpoint."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from crossbar.core.capability import CapabilityPoint
from crossbar.core.errors import build_error
from crossbar.core.types import ChatRequest
from crossbar.core.validation import UnsupportedCapability, validate_request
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
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"invalid request: {exc.errors()}",
            ).model_dump()
        )
        await ws.close()
        return

    try:
        adapter = registry.get(request.upstream)
    except AdapterNotFound:
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"unknown upstream '{request.upstream}'",
            ).model_dump()
        )
        await ws.close()
        return

    point = _find_point(adapter.static_capabilities(), request.upstream, request.model)
    if point is None:
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"({request.upstream}, {request.model}) is not in the catalogue",
            ).model_dump()
        )
        await ws.close()
        return

    try:
        validate_request(request, point)
    except UnsupportedCapability as exc:
        await ws.send_json(
            build_error(category="unsupported_capability", message=exc.message).model_dump()
        )
        await ws.close()
        return

    api_key = request.keys[request.upstream]
    try:
        async for event in adapter.execute_chat(request, point, api_key):
            await ws.send_json(event.model_dump())
    except WebSocketDisconnect:
        return
    except Exception as exc:  # noqa: BLE001 - bottom-of-stack safety
        await ws.send_json(
            build_error(category="translation_error", message=str(exc)).model_dump()
        )
    finally:
        await ws.close()


def _find_point(
    points: list[CapabilityPoint], upstream: str, model: str
) -> CapabilityPoint | None:
    for point in points:
        if point.upstream == upstream and point.model == model:
            return point
    return None
