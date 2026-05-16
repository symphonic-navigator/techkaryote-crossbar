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


def test_minimal_request_translates():
    body = translate_request(_base())
    assert body["model"] == "claude-sonnet-4-6"
    assert body["max_tokens"] == 1024
    assert body["stream"] is True
    assert body["messages"] == [
        {"role": "user", "content": [{"type": "text", "text": "Hi"}]}
    ]
    assert "system" not in body
    assert "tools" not in body
    assert "thinking" not in body


def test_system_prompt_translates():
    body = translate_request(_base(system="be terse"))
    assert body["system"] == "be terse"


def test_tools_translate():
    body = translate_request(
        _base(
            tools=[
                Tool(
                    name="get_weather",
                    description="Get weather.",
                    input_schema={"type": "object", "properties": {"loc": {"type": "string"}}},
                )
            ]
        )
    )
    assert body["tools"] == [
        {
            "name": "get_weather",
            "description": "Get weather.",
            "input_schema": {"type": "object", "properties": {"loc": {"type": "string"}}},
        }
    ]


def test_tool_choice_auto_omitted():
    body = translate_request(_base())
    assert "tool_choice" not in body


def test_tool_choice_required_becomes_any():
    body = translate_request(
        _base(
            tools=[Tool(name="t", description="d", input_schema={"type": "object"})],
            tool_choice="required",
        )
    )
    assert body["tool_choice"] == {"type": "any"}


def test_tool_choice_specific_becomes_tool():
    body = translate_request(
        _base(
            tools=[Tool(name="get_weather", description="d", input_schema={"type": "object"})],
            tool_choice="get_weather",
        )
    )
    assert body["tool_choice"] == {"type": "tool", "name": "get_weather"}


def test_reasoning_budget_tokens_translates_to_thinking():
    body = translate_request(_base(reasoning=ReasoningSpec(budget_tokens=8000)))
    assert body["thinking"] == {"type": "enabled", "budget_tokens": 8000}


def test_cache_breakpoints_translate_to_cache_control():
    body = translate_request(
        _base(
            messages=[
                Message(role="user", content=[TextBlock(text="prefix")]),
                Message(role="assistant", content=[TextBlock(text="ok")]),
                Message(role="user", content=[TextBlock(text="more")]),
            ],
            cache_breakpoints=[CacheBreakpoint(after_message_index=1, ttl="5m")],
        )
    )
    second_message_blocks = body["messages"][1]["content"]
    assert second_message_blocks[-1]["cache_control"] == {"type": "ephemeral", "ttl": "5m"}


def test_built_in_web_search_added_to_tools():
    body = translate_request(
        _base(built_in_tools=BuiltInTools(web_search=BuiltInToolConfig(enabled=True)))
    )
    assert any(
        tool.get("type") == "web_search_20250305" for tool in body.get("tools", [])
    )
