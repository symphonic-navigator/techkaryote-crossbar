"""Anthropic upstream adapter."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from importlib.resources import files
from pathlib import Path
from typing import Any, ClassVar

import httpx

from crossbar.core.capability import CapabilityPoint, load_capabilities_yaml
from crossbar.core.types import ChatRequest, StreamEvent
from crossbar.upstreams.anthropic.translate_error import translate_error
from crossbar.upstreams.anthropic.translate_request import translate_request
from crossbar.upstreams.anthropic.translate_stream import translate_stream
from crossbar.upstreams.base import MeResult, ProbeResult, UpstreamAdapter

ANTHROPIC_API_BASE = "https://api.anthropic.com"
ANTHROPIC_VERSION = "2023-06-01"


class AnthropicAdapter(UpstreamAdapter):
    upstream_id: ClassVar[str] = "anthropic"

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient | None = None,
        timeout: float = 300.0,
    ) -> None:
        self._http = http_client or httpx.AsyncClient(timeout=timeout)
        self._points = self._load_points()

    def _load_points(self) -> list[CapabilityPoint]:
        traversable = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
        return load_capabilities_yaml(Path(str(traversable)))

    def static_capabilities(self) -> list[CapabilityPoint]:
        return list(self._points)

    async def probe(self, api_key: str) -> ProbeResult:
        try:
            response = await self._http.get(
                f"{ANTHROPIC_API_BASE}/v1/models",
                headers=self._auth_headers(api_key),
            )
        except httpx.HTTPError:
            return ProbeResult(status="unreachable", points=[])

        if response.status_code in (401, 403):
            return ProbeResult(status="auth_failed", points=[])
        if response.status_code == 429:
            return ProbeResult(status="rate_limited", points=[])
        if response.status_code >= 400:
            return ProbeResult(status="unknown_error", points=[])

        # Successful probe: return our curated catalogue (not intersection with upstream's
        # /v1/models). The crossbar is curated, not catch-all.
        return ProbeResult(status="ok", points=list(self._points))

    async def execute_chat(
        self,
        request: ChatRequest,
        point: CapabilityPoint,
        api_key: str,
    ) -> AsyncIterator[StreamEvent]:
        body = translate_request(request, point=point)
        headers = self._auth_headers(api_key) | {"content-type": "application/json"}

        async with self._http.stream(
            "POST",
            f"{ANTHROPIC_API_BASE}/v1/messages",
            headers=headers,
            json=body,
        ) as response:
            if response.status_code >= 400:
                payload = await response.aread()
                try:
                    parsed = json.loads(payload.decode("utf-8"))
                except json.JSONDecodeError:
                    parsed = None
                retry_after = _parse_retry_after(response.headers.get("retry-after"))
                yield translate_error(
                    status_code=response.status_code,
                    body=parsed,
                    retry_after=retry_after,
                )
                return

            request_id = response.headers.get("request-id", "req_unknown")
            async for event in translate_stream(
                _parse_sse(response.aiter_bytes()),
                request_id=request_id,
            ):
                yield event

    async def me(self, api_key: str) -> MeResult | None:
        return MeResult(status="unsupported", account=None)

    @staticmethod
    def _auth_headers(api_key: str) -> dict[str, str]:
        return {
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }


def _parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None


async def _parse_sse(stream: AsyncIterator[bytes]) -> AsyncIterator[dict[str, Any]]:
    """Parse Anthropic's SSE byte stream into event dicts."""
    buffer = ""
    async for chunk in stream:
        buffer += chunk.decode("utf-8", errors="replace")
        while "\n\n" in buffer:
            block, _, buffer = buffer.partition("\n\n")
            data_lines = [
                line[len("data:"):].strip()
                for line in block.splitlines()
                if line.startswith("data:")
            ]
            if not data_lines:
                continue
            data = "\n".join(data_lines)
            if data == "[DONE]":
                continue
            try:
                yield json.loads(data)
            except json.JSONDecodeError:
                continue
