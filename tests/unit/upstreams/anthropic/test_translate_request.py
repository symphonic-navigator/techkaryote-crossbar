import pytest
from importlib.resources import files
from pathlib import Path

from crossbar.core.capability import load_capabilities_yaml
from crossbar.core.types import (
    BuiltInToolConfig,
    BuiltInTools,
    CacheBreakpoint,
    ChatRequest,
    Message,
    ReasoningSpec,
    TextBlock,
    Tool,
)
from crossbar.upstreams.anthropic.translate_request import translate_request


@pytest.fixture
def point():
    path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
    points = load_capabilities_yaml(Path(str(path)))
    return next(p for p in points if p.model == "claude-sonnet-4-6")


def _base(**overrides) -> ChatRequest:
    base = dict(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant"},
        messages=[Message(role="user", content=[TextBlock(text="Hi")])],
        max_output_tokens=1024,
    )
    base.update(overrides)
    return ChatRequest(**base)


def test_minimal_request_translates(point):
    body = translate_request(_base(), point=point)
    assert body["model"] == "claude-sonnet-4-6"
    assert body["max_tokens"] == 1024
    assert body["stream"] is True
    assert body["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "Hi"}]}
    ]
    assert "system" not in body
    assert "tools" not in body
    assert "thinking" not in body


def test_system_prompt_translates(point):
    body = translate_request(_base(system="be terse"), point=point)
    assert body["system"] == "be terse"


def test_tools_translate(point):
    body = translate_request(
        _base(
            tools=[
                Tool(
                    name="get_weather",
                    description="Get weather.",
                    input_schema={"type": "object", "properties": {"loc": {"type": "string"}}},
                )
            ]
        ),
        point=point,
    )
    assert body["tools"] == [
        {
            "name": "get_weather",
            "description": "Get weather.",
            "input_schema": {"type": "object", "properties": {"loc": {"type": "string"}}},
        }
    ]


def test_tool_choice_auto_omitted(point):
    body = translate_request(_base(), point=point)
    assert "tool_choice" not in body


def test_tool_choice_required_becomes_any(point):
    body = translate_request(
        _base(
            tools=[Tool(name="t", description="d", input_schema={"type": "object"})],
            tool_choice="required",
        ),
        point=point,
    )
    assert body["tool_choice"] == {"type": "any"}


def test_tool_choice_specific_becomes_tool(point):
    body = translate_request(
        _base(
            tools=[Tool(name="get_weather", description="d", input_schema={"type": "object"})],
            tool_choice="get_weather",
        ),
        point=point,
    )
    assert body["tool_choice"] == {"type": "tool", "name": "get_weather"}


def test_reasoning_budget_tokens_translates_to_thinking(point):
    body = translate_request(_base(reasoning=ReasoningSpec(budget_tokens=8000)), point=point)
    assert body["thinking"] == {"type": "enabled", "budget_tokens": 8000}


def test_cache_breakpoints_translate_to_cache_control(point):
    body = translate_request(
        _base(
            messages=[
                Message(role="user", content=[TextBlock(text="prefix")]),
                Message(role="assistant", content=[TextBlock(text="ok")]),
                Message(role="user", content=[TextBlock(text="more")]),
            ],
            cache_breakpoints=[CacheBreakpoint(after_message_index=1, ttl="5m")],
        ),
        point=point,
    )
    second_message_blocks = body["messages"][1]["content"]
    assert second_message_blocks[-1]["cache_control"] == {"type": "ephemeral", "ttl": "5m"}


def test_built_in_web_search_added_to_tools(point):
    body = translate_request(
        _base(built_in_tools=BuiltInTools(web_search=BuiltInToolConfig(enabled=True))),
        point=point,
    )
    assert any(
        tool.get("type") == "web_search_20250305" for tool in body.get("tools", [])
    )


def test_cache_breakpoints_truncated_to_capability_limit():
    """When client supplies more breakpoints than the point supports, drop the latest extras."""
    path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
    points = load_capabilities_yaml(Path(str(path)))
    point = next(p for p in points if p.model == "claude-sonnet-4-6")

    msgs = [Message(role="user", content=[TextBlock(text=f"m{i}")]) for i in range(6)]
    bps = [CacheBreakpoint(after_message_index=i, ttl="5m") for i in range(6)]
    body = translate_request(
        _base(messages=msgs, cache_breakpoints=bps),
        point=point,
    )
    # Only the first 4 messages should carry cache_control (num_cache_breakpoints=4)
    for i in range(4):
        assert body["messages"][i]["content"][-1].get("cache_control") is not None
    for i in (4, 5):
        assert "cache_control" not in body["messages"][i]["content"][-1]
