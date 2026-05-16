"""Discovery endpoint."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from crossbar.upstreams.base import ProbeResult, UpstreamAdapter
from crossbar.upstreams.registry import AdapterNotFound, AdapterRegistry


class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keys: dict[str, str]


class UpstreamDiscoveryResult(BaseModel):
    upstream: str
    status: str
    points: list[dict[str, Any]]


class DiscoveryResponse(BaseModel):
    schema_version: str
    upstreams: list[UpstreamDiscoveryResult]


router = APIRouter(prefix="/v1")


@router.post("/discovery", response_model=DiscoveryResponse)
async def discovery(payload: DiscoveryRequest, request: Request) -> DiscoveryResponse:
    registry: AdapterRegistry = request.app.state.registry

    resolved: list[tuple[str, UpstreamAdapter, str]] = []
    for upstream_id, api_key in payload.keys.items():
        try:
            adapter = registry.get(upstream_id)
        except AdapterNotFound:
            continue
        resolved.append((upstream_id, adapter, api_key))

    probe_coros = [adapter.probe(api_key) for _, adapter, api_key in resolved]
    probe_results: list[ProbeResult] = await asyncio.gather(*probe_coros) if probe_coros else []

    upstreams = [
        UpstreamDiscoveryResult(
            upstream=upstream_id,
            status=result.status,
            points=[p.model_dump() for p in result.points],
        )
        for (upstream_id, _, _), result in zip(resolved, probe_results, strict=True)
    ]
    return DiscoveryResponse(schema_version="1", upstreams=upstreams)
