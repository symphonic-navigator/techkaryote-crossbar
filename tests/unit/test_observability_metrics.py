import httpx
from fastapi.testclient import TestClient

from crossbar.main import create_app


def test_metrics_endpoint_exposes_prometheus_format(monkeypatch):
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"data": []})
    )
    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)

    client = TestClient(create_app())
    client.post("/v1/discovery", json={"keys": {"anthropic": "sk"}})
    response = client.get("/metrics")
    assert response.status_code == 200
    text = response.text
    assert "crossbar_upstream_probe_duration_seconds" in text
