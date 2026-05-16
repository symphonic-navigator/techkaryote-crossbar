import json
from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest

from crossbar.core.types import (
    ChatRequest,
    DoneEvent,
    Message,
    StartEvent,
    StreamEvent,
    TextBlock,
    TextDeltaEvent,
)
from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

RECORDINGS = Path(__file__).parent / "recordings"


def _sse_from_jsonl(jsonl: str) -> bytes:
    out = []
    for line in jsonl.splitlines():
        line = line.strip()
        if not line:
            continue
        event = json.loads(line)
        out.append(f"event: {event['type']}\ndata: {line}\n\n")
    return "".join(out).encode()


@pytest.mark.asyncio
async def test_static_capabilities_returns_three_models():
    adapter = AnthropicAdapter()
    points = adapter.static_capabilities()
    assert len(points) == 3
    assert {p.model for p in points} == {
        "claude-haiku-4-5",
        "claude-sonnet-4-6",
        "claude-opus-4-7",
    }


@pytest.mark.asyncio
async def test_probe_ok_returns_three_points():
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"data": [{"id": "claude-sonnet-4-6"}]})
    )
    adapter = AnthropicAdapter(http_client=httpx.AsyncClient(transport=transport))
    result = await adapter.probe("sk-ant")
    assert result.status == "ok"
    assert len(result.points) == 3
    await adapter._http.aclose()


@pytest.mark.asyncio
async def test_probe_auth_failed():
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            401, json={"error": {"type": "authentication_error", "message": "bad"}}
        )
    )
    adapter = AnthropicAdapter(http_client=httpx.AsyncClient(transport=transport))
    result = await adapter.probe("sk-ant")
    assert result.status == "auth_failed"
    assert result.points == []
    await adapter._http.aclose()


@pytest.mark.asyncio
async def test_execute_chat_streams_canonical_events():
    sse_body = _sse_from_jsonl((RECORDINGS / "basic_chat.jsonl").read_text())

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "sk-ant"
        return httpx.Response(200, content=sse_body, headers={"content-type": "text/event-stream"})

    transport = httpx.MockTransport(handler)
    adapter = AnthropicAdapter(http_client=httpx.AsyncClient(transport=transport))

    request = ChatRequest(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant"},
        messages=[Message(role="user", content=[TextBlock(text="Hi")])],
        max_output_tokens=128,
    )
    point = adapter.static_capabilities()[1]
    events: list[StreamEvent] = [
        e async for e in adapter.execute_chat(request, point, "sk-ant")
    ]
    types = [e.type for e in events]
    assert types[0] == "start"
    assert types[-1] == "done"
    assert "text.delta" in types
    await adapter._http.aclose()
