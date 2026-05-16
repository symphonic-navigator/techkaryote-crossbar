"""Translate Anthropic SSE event stream into canonical StreamEvents."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from crossbar.core.types import (
    DoneEvent,
    StartEvent,
    StreamEvent,
    TextDeltaEvent,
    ThinkingDeltaEvent,
    ToolCallCompleteEvent,
    ToolCallInputDeltaEvent,
    ToolCallStartEvent,
    UsageEvent,
)
from crossbar.core.usage import UsageAccumulator

_STOP_REASON_MAP: dict[str, str] = {
    "end_turn": "stop",
    "max_tokens": "max_tokens",
    "stop_sequence": "stop",
    "tool_use": "tool_use",
    "refusal": "content_filtered",
    "pause_turn": "stop",
}


async def translate_stream(
    upstream_events: AsyncIterator[dict[str, Any]],
    *,
    request_id: str,
) -> AsyncIterator[StreamEvent]:
    """Yield canonical StreamEvents corresponding to the Anthropic SSE event stream."""
    yield StartEvent(request_id=request_id)

    usage = UsageAccumulator()
    block_kinds: dict[int, str] = {}
    tool_use_state: dict[int, dict[str, Any]] = {}
    tool_use_input_buffer: dict[int, list[str]] = {}
    stop_reason_raw: str | None = None

    async for event in upstream_events:
        etype = event.get("type")

        if etype == "message_start":
            message = event.get("message", {})
            up_usage = message.get("usage", {})
            usage.add_input(int(up_usage.get("input_tokens", 0) or 0))
            usage.add_cache_read(int(up_usage.get("cache_read_input_tokens", 0) or 0))
            creation = int(up_usage.get("cache_creation_input_tokens", 0) or 0)
            if creation:
                usage.add_cache_write("5m", creation)

        elif etype == "content_block_start":
            idx = event["index"]
            block = event.get("content_block", {})
            kind = block.get("type")
            block_kinds[idx] = kind
            if kind == "tool_use":
                tool_use_state[idx] = {"id": block["id"], "name": block["name"]}
                tool_use_input_buffer[idx] = []
                yield ToolCallStartEvent(id=block["id"], name=block["name"])

        elif etype == "content_block_delta":
            idx = event["index"]
            delta = event.get("delta", {})
            dtype = delta.get("type")
            if dtype == "text_delta":
                yield TextDeltaEvent(text=delta.get("text", ""))
            elif dtype == "thinking_delta":
                yield ThinkingDeltaEvent(text=delta.get("thinking", ""))
            elif dtype == "input_json_delta":
                state = tool_use_state[idx]
                fragment = delta.get("partial_json", "")
                tool_use_input_buffer[idx].append(fragment)
                yield ToolCallInputDeltaEvent(id=state["id"], delta=fragment)

        elif etype == "content_block_stop":
            idx = event["index"]
            if block_kinds.get(idx) == "tool_use":
                state = tool_use_state[idx]
                raw = "".join(tool_use_input_buffer[idx])
                parsed = json.loads(raw) if raw.strip() else {}
                yield ToolCallCompleteEvent(id=state["id"], input=parsed)

        elif etype == "message_delta":
            delta = event.get("delta", {})
            if delta.get("stop_reason"):
                stop_reason_raw = delta["stop_reason"]
            up_usage = event.get("usage", {})
            output = int(up_usage.get("output_tokens", 0) or 0)
            if output:
                usage.add_output(output)

        elif etype == "message_stop":
            yield usage.build()
            mapped = _STOP_REASON_MAP.get(stop_reason_raw or "", "stop")
            yield DoneEvent(stop_reason=mapped)  # type: ignore[arg-type]
