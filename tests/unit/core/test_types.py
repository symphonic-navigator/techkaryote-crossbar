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
