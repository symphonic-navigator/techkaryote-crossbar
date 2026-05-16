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
    model_config = ConfigDict(extra="ignore")

    name: str
    description: str
    input_schema: dict[str, Any]


# --- Reasoning and built-in tools ------------------------------------------


class ReasoningSpec(BaseModel):
    model_config = ConfigDict(extra="ignore")

    effort: Literal["low", "medium", "high"] | None = None
    budget_tokens: int | None = None


class BuiltInToolConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")

    enabled: bool = False
    max_uses: int | None = None


class BuiltInTools(BaseModel):
    model_config = ConfigDict(extra="ignore")

    web_search: BuiltInToolConfig = Field(default_factory=BuiltInToolConfig)
    web_fetch: BuiltInToolConfig = Field(default_factory=BuiltInToolConfig)


# --- Cache breakpoints ------------------------------------------------------


class CacheBreakpoint(BaseModel):
    model_config = ConfigDict(extra="ignore")

    after_message_index: int
    ttl: Literal["5m", "1h"]


# --- Tool choice ------------------------------------------------------------

ToolChoice = str  # one of {"auto", "none", "required"} or a tool name


# --- Chat request -----------------------------------------------------------


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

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


# --- Stream events ----------------------------------------------------------


class StartEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["start"] = "start"
    request_id: str


class TextDeltaEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["text.delta"] = "text.delta"
    text: str


class ThinkingDeltaEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["thinking.delta"] = "thinking.delta"
    text: str


class ToolCallStartEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["tool_call.start"] = "tool_call.start"
    id: str
    name: str


class ToolCallInputDeltaEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["tool_call.input.delta"] = "tool_call.input.delta"
    id: str
    delta: str


class ToolCallCompleteEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["tool_call.complete"] = "tool_call.complete"
    id: str
    input: dict[str, Any]


class UsageEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["usage"] = "usage"
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: dict[str, int] = Field(default_factory=dict)
    per_call_fees: dict[str, float] = Field(default_factory=dict)


class DoneEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["done"] = "done"
    stop_reason: Literal["stop", "max_tokens", "tool_use", "content_filtered", "error"]


ErrorCategory = Literal[
    "auth_failed",
    "rate_limited",
    "context_too_long",
    "content_filtered",
    "unsupported_capability",
    "upstream_error",
    "translation_error",
    "network_error",
    "timeout",
]


class UpstreamError(BaseModel):
    model_config = ConfigDict(extra="allow")
    status: int | None = None
    body: str | None = None


class ErrorEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type: Literal["error"] = "error"
    category: ErrorCategory
    message: str
    retry_after_seconds: int | None = None
    upstream: UpstreamError | None = None


StreamEvent = Annotated[
    Union[
        StartEvent,
        TextDeltaEvent,
        ThinkingDeltaEvent,
        ToolCallStartEvent,
        ToolCallInputDeltaEvent,
        ToolCallCompleteEvent,
        UsageEvent,
        DoneEvent,
        ErrorEvent,
    ],
    Field(discriminator="type"),
]
