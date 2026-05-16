import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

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
from crossbar.upstreams.anthropic.translate_stream import translate_stream

RECORDINGS = Path(__file__).parent / "recordings"


async def _replay(filename: str) -> AsyncIterator[dict]:
    for line in (RECORDINGS / filename).read_text().splitlines():
        if line.strip():
            yield json.loads(line)


async def _collect(it: AsyncIterator[StreamEvent]) -> list[StreamEvent]:
    return [e async for e in it]


@pytest.mark.asyncio
async def test_basic_chat_translates_to_expected_events():
    events = await _collect(translate_stream(_replay("basic_chat.jsonl"), request_id="req_1"))
    types = [e.type for e in events]
    assert types == ["start", "text.delta", "text.delta", "usage", "done"]

    assert isinstance(events[0], StartEvent) and events[0].request_id == "req_1"
    assert isinstance(events[1], TextDeltaEvent) and events[1].text == "Hi"
    assert isinstance(events[2], TextDeltaEvent) and events[2].text == " there!"
    usage = events[3]
    assert isinstance(usage, UsageEvent)
    assert usage.input_tokens == 10
    assert usage.output_tokens == 3
    done = events[4]
    assert isinstance(done, DoneEvent) and done.stop_reason == "stop"


@pytest.mark.asyncio
async def test_thinking_translates_to_thinking_delta_events():
    events = await _collect(translate_stream(_replay("with_thinking.jsonl"), request_id="req_2"))
    types = [e.type for e in events]
    assert "thinking.delta" in types
    thinking = next(e for e in events if isinstance(e, ThinkingDeltaEvent))
    assert thinking.text == "Let me think..."


@pytest.mark.asyncio
async def test_tool_use_translates_to_tool_call_events():
    events = await _collect(translate_stream(_replay("with_tool_use.jsonl"), request_id="req_3"))
    types = [e.type for e in events]
    assert types == [
        "start",
        "tool_call.start",
        "tool_call.input.delta",
        "tool_call.input.delta",
        "tool_call.complete",
        "usage",
        "done",
    ]

    start = next(e for e in events if isinstance(e, ToolCallStartEvent))
    assert start.id == "tc_abc" and start.name == "get_weather"

    deltas = [e for e in events if isinstance(e, ToolCallInputDeltaEvent)]
    assert "".join(d.delta for d in deltas) == '{"location": "Wien"}'

    complete = next(e for e in events if isinstance(e, ToolCallCompleteEvent))
    assert complete.input == {"location": "Wien"}

    usage = next(e for e in events if isinstance(e, UsageEvent))
    assert usage.input_tokens == 15
    assert usage.output_tokens == 12
    assert usage.cache_read_tokens == 100
    assert usage.cache_write_tokens == {"5m": 50}

    done = next(e for e in events if isinstance(e, DoneEvent))
    assert done.stop_reason == "tool_use"
