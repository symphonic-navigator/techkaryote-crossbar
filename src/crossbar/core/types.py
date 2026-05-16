"""Canonical wire-shape types for the crossbar."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field

# --- Content blocks ---------------------------------------------------------


class TextBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["text"] = "text"
    text: str


class ImageSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: Literal["jpeg", "png", "gif", "webp"]
    data_base64: str


class ImageBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["image"] = "image"
    source: ImageSource


class ToolUseBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["tool_use"] = "tool_use"
    id: str
    name: str
    input: dict[str, Any]


class ToolResultBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str
    content: list["ContentBlock"]
    is_error: bool = False


ContentBlock = Annotated[
    Union[TextBlock, ImageBlock, ToolUseBlock, ToolResultBlock],
    Field(discriminator="type"),
]

ToolResultBlock.model_rebuild()

# --- Messages ---------------------------------------------------------------


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: list[ContentBlock]


# --- Tools ------------------------------------------------------------------


class Tool(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    input_schema: dict[str, Any]


# --- Reasoning and built-in tools ------------------------------------------


class ReasoningSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effort: Literal["low", "medium", "high"] | None = None
    budget_tokens: int | None = None


class BuiltInToolConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    max_uses: int | None = None


class BuiltInTools(BaseModel):
    model_config = ConfigDict(extra="forbid")

    web_search: BuiltInToolConfig = Field(default_factory=BuiltInToolConfig)
    web_fetch: BuiltInToolConfig = Field(default_factory=BuiltInToolConfig)


# --- Cache breakpoints ------------------------------------------------------


class CacheBreakpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    after_message_index: int
    ttl: Literal["5m", "1h"]


# --- Tool choice ------------------------------------------------------------

ToolChoice = str  # one of {"auto", "none", "required"} or a tool name


# --- Chat request -----------------------------------------------------------


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["request"] = "request"
    upstream: str
    model: str
    keys: dict[str, str]

    system: str | None = None
    messages: list[Message]

    tools: list[Tool] = Field(default_factory=list)
    tool_choice: ToolChoice = "auto"

    built_in_tools: BuiltInTools = Field(default_factory=BuiltInTools)

    reasoning: ReasoningSpec | None = None

    cache_breakpoints: list[CacheBreakpoint] = Field(default_factory=list)

    max_output_tokens: int
    temperature: float | None = None
    top_p: float | None = None
    stop: list[str] | None = None
