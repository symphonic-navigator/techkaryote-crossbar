import httpx
from fastapi.testclient import TestClient

from crossbar.main import create_app


def test_discovery_returns_anthropic_points_on_ok_key(monkeypatch):
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"data": []}))

    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)

    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"anthropic": "sk-ant"}})
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1"
    [anthropic_result] = body["upstreams"]
    assert anthropic_result["upstream"] == "anthropic"
    assert anthropic_result["status"] == "ok"
    assert len(anthropic_result["points"]) == 3


def test_discovery_reports_auth_failed(monkeypatch):
    transport = httpx.MockTransport(
        lambda req: httpx.Response(401, json={"error": {"type": "authentication_error"}})
    )

    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)

    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"anthropic": "bad"}})
    body = response.json()
    assert body["upstreams"][0]["status"] == "auth_failed"
    assert body["upstreams"][0]["points"] == []


def test_discovery_unknown_upstream_in_keys_is_skipped():
    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"unknown-upstream": "x"}})
    assert response.status_code == 200
    body = response.json()
    assert body["upstreams"] == []
