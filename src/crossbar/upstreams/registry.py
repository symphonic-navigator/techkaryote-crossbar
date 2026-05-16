"""Adapter registry."""

from __future__ import annotations

from crossbar.upstreams.base import UpstreamAdapter


class AdapterNotFound(Exception):
    def __init__(self, upstream_id: str) -> None:
        super().__init__(f"no adapter registered for upstream '{upstream_id}'")
        self.upstream_id = upstream_id


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, UpstreamAdapter] = {}

    def register(self, adapter: UpstreamAdapter) -> None:
        self._adapters[adapter.upstream_id] = adapter

    def get(self, upstream_id: str) -> UpstreamAdapter:
        if upstream_id not in self._adapters:
            raise AdapterNotFound(upstream_id)
        return self._adapters[upstream_id]

    def all(self) -> list[UpstreamAdapter]:
        return list(self._adapters.values())
