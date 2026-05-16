import pytest
from pydantic import ValidationError

from crossbar.core.types import (
    ImageBlock,
    ImageSource,
    Message,
    TextBlock,
    Tool,
    ToolResultBlock,
    ToolUseBlock,
)


def test_text_block_roundtrip():
    block = TextBlock(text="hello")
    assert block.type == "text"
    data = block.model_dump()
    assert data == {"type": "text", "text": "hello"}
    parsed = TextBlock.model_validate(data)
    assert parsed == block


def test_image_block_requires_source():
    block = ImageBlock(source=ImageSource(format="jpeg", data_base64="abc"))
    assert block.type == "image"
    assert block.source.format == "jpeg"


def test_tool_use_block_carries_input():
    block = ToolUseBlock(id="tc_1", name="get_weather", input={"location": "Wien"})
    assert block.type == "tool_use"
    assert block.input == {"location": "Wien"}


def test_tool_result_block_contains_blocks():
    inner = TextBlock(text="sunny")
    block = ToolResultBlock(tool_use_id="tc_1", content=[inner], is_error=False)
    assert block.type == "tool_result"
    assert block.content[0].text == "sunny"


def test_message_user_with_mixed_blocks():
    message = Message(
        role="user",
        content=[
            TextBlock(text="see this:"),
            ImageBlock(source=ImageSource(format="png", data_base64="aGk=")),
        ],
    )
    assert message.role == "user"
    assert len(message.content) == 2


def test_message_rejects_unknown_role():
    with pytest.raises(ValidationError):
        Message(role="system", content=[TextBlock(text="x")])  # type: ignore[arg-type]


def test_tool_carries_schema():
    tool = Tool(
        name="get_weather",
        description="Get current weather.",
        input_schema={"type": "object", "properties": {"loc": {"type": "string"}}},
    )
    assert tool.name == "get_weather"
    assert tool.input_schema["type"] == "object"


from crossbar.core.types import (
    BuiltInToolConfig,
    BuiltInTools,
    CacheBreakpoint,
    ChatRequest,
    ReasoningSpec,
    ToolChoice,
)


def test_chat_request_minimal():
    request = ChatRequest(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant-xxx"},
        messages=[
            Message(role="user", content=[TextBlock(text="Hi")]),
        ],
        max_output_tokens=1024,
    )
    assert request.upstream == "anthropic"
    assert request.tools == []
    assert request.tool_choice == "auto"
    assert request.built_in_tools == BuiltInTools()
    assert request.cache_breakpoints == []


def test_chat_request_full():
    request = ChatRequest(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant-xxx"},
        system="be terse",
        messages=[Message(role="user", content=[TextBlock(text="Hi")])],
        tools=[Tool(name="t", description="d", input_schema={"type": "object"})],
        tool_choice="required",
        built_in_tools=BuiltInTools(web_search=BuiltInToolConfig(enabled=True)),
        reasoning=ReasoningSpec(effort="medium"),
        cache_breakpoints=[CacheBreakpoint(after_message_index=0, ttl="5m")],
        max_output_tokens=2048,
        temperature=0.5,
        stop=["\n\n"],
    )
    assert request.system == "be terse"
    assert request.reasoning is not None and request.reasoning.effort == "medium"
    assert request.cache_breakpoints[0].ttl == "5m"


def test_chat_request_tool_choice_specific_name():
    request = ChatRequest(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant"},
        messages=[Message(role="user", content=[TextBlock(text="Hi")])],
        max_output_tokens=128,
        tool_choice="get_weather",
    )
    assert request.tool_choice == "get_weather"


from crossbar.core.types import (
    DoneEvent,
    ErrorEvent,
    StartEvent,
    StreamEvent,
    TextDeltaEvent,
    ThinkingDeltaEvent,
    ToolCallCompleteEvent,
    ToolCallInputDeltaEvent,
    ToolCallStartEvent,
    UsageEvent,
)
from pydantic import TypeAdapter


def test_text_delta_event_roundtrip():
    event = TextDeltaEvent(text="hi")
    data = event.model_dump()
    assert data == {"type": "text.delta", "text": "hi"}
    parsed = TypeAdapter(StreamEvent).validate_python(data)
    assert parsed == event


def test_done_event_with_stop_reason():
    event = DoneEvent(stop_reason="tool_use")
    assert event.type == "done"
    assert event.stop_reason == "tool_use"


def test_usage_event_defaults_all_fields_zero():
    event = UsageEvent()
    assert event.input_tokens == 0
    assert event.output_tokens == 0
    assert event.reasoning_tokens == 0
    assert event.cache_read_tokens == 0
    assert event.cache_write_tokens == {}
    assert event.per_call_fees == {}


def test_error_event_minimal():
    event = ErrorEvent(category="rate_limited", message="slow down")
    assert event.type == "error"
    assert event.retry_after_seconds is None
    assert event.upstream is None
