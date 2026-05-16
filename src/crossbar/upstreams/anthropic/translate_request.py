"""Translate a canonical ChatRequest into an Anthropic Messages-API request body."""

from __future__ import annotations

from typing import Any

from crossbar.core.capability import CapabilityPoint
from crossbar.core.types import (
    CacheBreakpoint,
    ChatRequest,
    ImageBlock,
    Message,
    TextBlock,
    Tool,
    ToolResultBlock,
    ToolUseBlock,
)


def translate_request(request: ChatRequest, *, point: CapabilityPoint) -> dict[str, Any]:
    """Build the Anthropic Messages-API request body from a canonical ChatRequest."""
    body: dict[str, Any] = {
        "model": request.model,
        "max_tokens": request.max_output_tokens,
        "stream": True,
        "messages": [_message_to_anthropic(m) for m in request.messages],
    }

    if request.system is not None:
        body["system"] = request.system

    if request.temperature is not None:
        body["temperature"] = request.temperature
    if request.top_p is not None:
        body["top_p"] = request.top_p
    if request.stop:
        body["stop_sequences"] = request.stop

    tools = [_tool_to_anthropic(t) for t in request.tools]
    if request.built_in_tools.web_search.enabled:
        tools.append({"type": "web_search_20250305", "name": "web_search"})
    if request.built_in_tools.web_fetch.enabled:
        tools.append({"type": "web_fetch_20250910", "name": "web_fetch"})
    if tools:
        body["tools"] = tools

    if request.tool_choice != "auto":
        body["tool_choice"] = _tool_choice_to_anthropic(request.tool_choice, request.tools)

    if request.reasoning is not None and request.reasoning.budget_tokens is not None:
        body["thinking"] = {
            "type": "enabled",
            "budget_tokens": request.reasoning.budget_tokens,
        }

    if request.cache_breakpoints:
        _apply_cache_breakpoints(
            body["messages"],
            request.cache_breakpoints,
            max_count=point.caching.num_cache_breakpoints,
        )

    return body


def _message_to_anthropic(message: Message) -> dict[str, Any]:
    return {
        "role": message.role,
        "content": [_block_to_anthropic(b) for b in message.content],
    }


def _block_to_anthropic(block: Any) -> dict[str, Any]:
    if isinstance(block, TextBlock):
        return {"type": "text", "text": block.text}
    if isinstance(block, ImageBlock):
        media_type = f"image/{block.source.format}"
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": block.source.data_base64,
            },
        }
    if isinstance(block, ToolUseBlock):
        return {"type": "tool_use", "id": block.id, "name": block.name, "input": block.input}
    if isinstance(block, ToolResultBlock):
        return {
            "type": "tool_result",
            "tool_use_id": block.tool_use_id,
            "content": [_block_to_anthropic(b) for b in block.content],
            "is_error": block.is_error,
        }
    raise ValueError(f"Unknown content block: {type(block).__name__}")


def _tool_to_anthropic(tool: Tool) -> dict[str, Any]:
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": tool.input_schema,
    }


def _tool_choice_to_anthropic(choice: str, tools: list[Tool]) -> dict[str, Any]:
    if choice == "none":
        return {"type": "none"}
    if choice == "required":
        return {"type": "any"}
    return {"type": "tool", "name": choice}


def _apply_cache_breakpoints(
    messages: list[dict[str, Any]],
    breakpoints: list[CacheBreakpoint],
    max_count: int,
) -> None:
    # Keep only the earliest max_count breakpoints; drop any later extras.
    effective = sorted(breakpoints, key=lambda bp: bp.after_message_index)[:max_count]
    for bp in effective:
        if 0 <= bp.after_message_index < len(messages):
            blocks = messages[bp.after_message_index]["content"]
            if blocks:
                blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral", "ttl": bp.ttl}}
