import os

import pytest
from fastapi.testclient import TestClient

from crossbar.main import create_app

RUN = os.environ.get("RUN_INTEGRATION_TESTS") == "1"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

pytestmark = pytest.mark.skipif(
    not RUN or not ANTHROPIC_KEY,
    reason="set RUN_INTEGRATION_TESTS=1 and ANTHROPIC_API_KEY to run",
)


def test_live_discovery_lists_curated_anthropic_models():
    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"anthropic": ANTHROPIC_KEY}})
    assert response.status_code == 200
    body = response.json()
    [anthropic] = body["upstreams"]
    assert anthropic["status"] == "ok"
    slugs = {p["slug"] for p in anthropic["points"]}
    assert slugs == {
        "anthropic:claude-haiku-4-5",
        "anthropic:claude-sonnet-4-6",
        "anthropic:claude-opus-4-7",
    }


def test_live_chat_basic_completion():
    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "anthropic",
        "model": "claude-haiku-4-5",
        "keys": {"anthropic": ANTHROPIC_KEY},
        "messages": [
            {"role": "user", "content": [{"type": "text", "text": "Say exactly: pong"}]}
        ],
        "max_output_tokens": 32,
    }
    text_chunks: list[str] = []
    saw_done = False
    saw_usage = False
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        while True:
            event = ws.receive_json()
            if event["type"] == "text.delta":
                text_chunks.append(event["text"])
            if event["type"] == "usage":
                saw_usage = True
            if event["type"] == "done":
                saw_done = True
                break
            if event["type"] == "error":
                pytest.fail(f"unexpected error: {event}")
    assert saw_usage
    assert saw_done
    assert "pong" in "".join(text_chunks).lower()
