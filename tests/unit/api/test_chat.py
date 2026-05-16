"""Tests for the WebSocket /v1/chat endpoint."""

import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from crossbar.main import create_app

RECORDINGS = Path(__file__).parent.parent / "upstreams" / "anthropic" / "recordings"


def _sse_from_jsonl(jsonl: str) -> bytes:
    out = []
    for line in jsonl.splitlines():
        line = line.strip()
        if not line:
            continue
        event = json.loads(line)
        out.append(f"event: {event['type']}\ndata: {line}\n\n")
    return "".join(out).encode()


def _patch_anthropic_http(monkeypatch, sse_body: bytes) -> None:
    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=sse_body, headers={"content-type": "text/event-stream"})

    transport = httpx.MockTransport(handler)
    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)


def test_chat_ws_streams_events(monkeypatch):
    sse = _sse_from_jsonl((RECORDINGS / "basic_chat.jsonl").read_text())
    _patch_anthropic_http(monkeypatch, sse)

    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "anthropic",
        "model": "claude-sonnet-4-6",
        "keys": {"anthropic": "sk-ant"},
        "messages": [
            {"role": "user", "content": [{"type": "text", "text": "Hi"}]}
        ],
        "max_output_tokens": 128,
    }
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        events = []
        while True:
            event = ws.receive_json()
            events.append(event)
            if event["type"] in ("done", "error"):
                break
    types = [e["type"] for e in events]
    assert types[0] == "start"
    assert types[-1] == "done"
    assert "text.delta" in types


def test_chat_ws_rejects_unknown_upstream():
    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "unknown",
        "model": "x",
        "keys": {"unknown": "x"},
        "messages": [{"role": "user", "content": [{"type": "text", "text": "Hi"}]}],
        "max_output_tokens": 64,
    }
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        event = ws.receive_json()
        assert event["type"] == "error"
        assert event["category"] == "unsupported_capability"


def test_chat_ws_rejects_capability_violation():
    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "anthropic",
        "model": "claude-sonnet-4-6",
        "keys": {"anthropic": "sk-ant"},
        "messages": [{"role": "user", "content": [{"type": "text", "text": "Hi"}]}],
        "max_output_tokens": 9_000_000,
    }
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        event = ws.receive_json()
        assert event["type"] == "error"
        assert event["category"] == "unsupported_capability"
