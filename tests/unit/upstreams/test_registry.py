from collections.abc import AsyncIterator

import pytest

from crossbar.core.capability import CapabilityPoint
from crossbar.core.types import ChatRequest, StreamEvent
from crossbar.upstreams.base import ProbeResult, UpstreamAdapter
from crossbar.upstreams.registry import AdapterRegistry, AdapterNotFound


class _FakeAdapter(UpstreamAdapter):
    upstream_id = "fake"

    async def probe(self, api_key: str) -> ProbeResult:
        return ProbeResult(status="ok", points=[])

    async def execute_chat(
        self,
        request: ChatRequest,
        point: CapabilityPoint,
        api_key: str,
    ) -> AsyncIterator[StreamEvent]:
        if False:
            yield  # type: ignore[unreachable]

    def static_capabilities(self) -> list[CapabilityPoint]:
        return []

    async def me(self, api_key: str):
        return None


def test_registry_returns_registered_adapter():
    registry = AdapterRegistry()
    adapter = _FakeAdapter()
    registry.register(adapter)
    assert registry.get("fake") is adapter


def test_registry_raises_for_unknown_upstream():
    registry = AdapterRegistry()
    with pytest.raises(AdapterNotFound):
        registry.get("nope")


def test_registry_lists_all_adapters():
    registry = AdapterRegistry()
    registry.register(_FakeAdapter())
    assert [a.upstream_id for a in registry.all()] == ["fake"]
