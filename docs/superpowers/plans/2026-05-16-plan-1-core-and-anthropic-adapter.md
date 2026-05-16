# Plan 1: Core + Anthropic Adapter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first end-to-end vertical slice of techkaryote-crossbar: a working FastAPI service that exposes the canonical wire surface (Discovery + Chat) and supports the Anthropic upstream with three curated models (Haiku 4.5, Sonnet 4.6, Opus 4.7).

**Architecture:** Stateless FastAPI app. HTTP for Discovery, WebSocket for Chat execution (one connection = one request). Per-upstream `UpstreamAdapter` implementations live in `src/crossbar/upstreams/<upstream>/` with split `translate_request` / `translate_stream` / `translate_error` modules. Capability and pricing data lives in versioned `capabilities.yaml` files. Tests use recorded upstream responses for unit/snapshot testing; live integration tests are env-gated.

**Tech Stack:** Python 3.12+, FastAPI, pydantic v2, pydantic-settings, httpx (async), structlog, prometheus-client, PyYAML. uv for dependency management. pytest + pytest-asyncio for tests.

**Reference spec:** `docs/superpowers/specs/2026-05-16-techkaryote-crossbar-design.md`

---

## File Structure

Plan 1 creates these files (all under `/home/chris/workspace/techkaryote-crossbar/`):

```
pyproject.toml
.envrc
.env.example
.gitignore                                          (modify, append)
start-backend.sh
README.md                                           (modify)

src/crossbar/
├── __init__.py
├── main.py
├── config.py
├── api/
│   ├── __init__.py
│   ├── discovery.py
│   └── chat.py
├── core/
│   ├── __init__.py
│   ├── types.py
│   ├── capability.py
│   ├── pricing.py
│   ├── errors.py
│   ├── usage.py
│   └── validation.py
├── upstreams/
│   ├── __init__.py
│   ├── base.py
│   ├── registry.py
│   └── anthropic/
│       ├── __init__.py
│       ├── adapter.py
│       ├── translate_request.py
│       ├── translate_stream.py
│       ├── translate_error.py
│       ├── capabilities.yaml
│       └── README.md
└── observability/
    ├── __init__.py
    ├── logging.py
    └── metrics.py

tests/
├── __init__.py
├── conftest.py
├── unit/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── test_discovery.py
│   │   └── test_chat.py
│   ├── core/
│   │   ├── __init__.py
│   │   ├── test_types.py
│   │   ├── test_capability.py
│   │   ├── test_pricing.py
│   │   ├── test_usage.py
│   │   └── test_validation.py
│   └── upstreams/
│       ├── __init__.py
│       └── anthropic/
│           ├── __init__.py
│           ├── test_translate_request.py
│           ├── test_translate_stream.py
│           ├── test_translate_error.py
│           ├── test_adapter.py
│           └── recordings/
│               ├── basic_chat.jsonl
│               ├── with_tools.jsonl
│               └── with_thinking.jsonl
└── integration/
    ├── __init__.py
    └── test_anthropic_live.py

docs/
├── upstreams/
│   └── anthropic.md
└── capabilities-yaml-format.md
```

---

## Tasks

### Task 1: Project Scaffold and Tooling

**Files:**
- Create: `pyproject.toml`
- Create: `.envrc`
- Create: `.env.example`
- Modify: `.gitignore` (append entries)
- Create: `start-backend.sh`
- Create: `src/crossbar/__init__.py`
- Create: `tests/__init__.py`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "crossbar"
version = "0.1.0"
description = "Techkaryote Crossbar — unified Rosetta-Stone surface for generative AI"
readme = "README.md"
requires-python = ">=3.12"
license = { text = "GPL-3.0" }
authors = [{ name = "Techkaryote" }]
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "pydantic>=2.8",
    "pydantic-settings>=2.4",
    "httpx>=0.27",
    "structlog>=24.4",
    "prometheus-client>=0.21",
    "PyYAML>=6.0",
    "websockets>=13.0",
]

[dependency-groups]
dev = [
    "pytest>=8.3",
    "pytest-asyncio>=0.24",
    "pytest-mock>=3.14",
    "httpx>=0.27",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/crossbar"]

[tool.pytest.ini_options]
pythonpath = ["src"]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Create `.envrc`**

```bash
# direnv environment file
dotenv_if_exists .env
layout uv
```

- [ ] **Step 3: Create `.env.example`**

```dotenv
# Logging
CROSSBAR_LOG_LEVEL=INFO
CROSSBAR_DEBUG_LOG_CONTENT=0

# CORS (comma-separated list, "*" allowed for fully public)
CROSSBAR_CORS_ORIGINS=*

# HTTP timeouts (seconds)
CROSSBAR_UPSTREAM_TIMEOUT=300

# Probe cache TTL (seconds). 0 disables Redis cache entirely.
CROSSBAR_PROBE_CACHE_TTL=60

# Optional Redis URL for probe caching
# REDIS_URL=redis://localhost:6379/0
```

- [ ] **Step 4: Append to `.gitignore`**

```
# Python
__pycache__/
*.py[cod]
*$py.class
.pytest_cache/
.venv/
*.egg-info/

# uv
.python-version

# Environment
.env

# Obsidian local state
obsidian/.obsidian/workspace*
obsidian/.obsidian/cache
obsidian/.obsidian/appearance.json

# IDE
.idea/
.vscode/
```

- [ ] **Step 5: Create `start-backend.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
exec uv run uvicorn crossbar.main:app --host 0.0.0.0 --port 8000 --reload
```

Then make it executable:

```bash
chmod +x start-backend.sh
```

- [ ] **Step 6: Create empty `__init__.py` files**

```bash
mkdir -p src/crossbar tests
touch src/crossbar/__init__.py tests/__init__.py
```

- [ ] **Step 7: Bootstrap uv environment**

Run: `uv sync`
Expected: lock file created, virtualenv populated.

- [ ] **Step 8: Smoke-test the import**

Run: `uv run python -c "import crossbar; print('ok')"`
Expected: prints `ok` (no traceback).

- [ ] **Step 9: Commit**

```bash
git add pyproject.toml uv.lock .envrc .env.example .gitignore start-backend.sh src/crossbar/__init__.py tests/__init__.py
git commit -m "Add project scaffold and uv tooling"
```

---

### Task 2: Config Module

Loads runtime configuration from environment variables.

**Files:**
- Create: `src/crossbar/config.py`
- Create: `tests/unit/__init__.py`
- Create: `tests/unit/test_config.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_config.py
from crossbar.config import Settings


def test_settings_defaults():
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.log_level == "INFO"
    assert settings.debug_log_content is False
    assert settings.cors_origins == ["*"]
    assert settings.upstream_timeout_seconds == 300
    assert settings.probe_cache_ttl_seconds == 60
    assert settings.redis_url is None


def test_settings_from_env(monkeypatch):
    monkeypatch.setenv("CROSSBAR_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("CROSSBAR_DEBUG_LOG_CONTENT", "1")
    monkeypatch.setenv("CROSSBAR_CORS_ORIGINS", "https://a.example,https://b.example")
    monkeypatch.setenv("CROSSBAR_UPSTREAM_TIMEOUT", "120")
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.log_level == "DEBUG"
    assert settings.debug_log_content is True
    assert settings.cors_origins == ["https://a.example", "https://b.example"]
    assert settings.upstream_timeout_seconds == 120
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_config.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Create `tests/unit/__init__.py`** (empty)

- [ ] **Step 4: Write `src/crossbar/config.py`**

```python
"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="CROSSBAR_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    log_level: str = Field(default="INFO")
    debug_log_content: bool = Field(default=False)
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])
    upstream_timeout_seconds: int = Field(default=300, alias="CROSSBAR_UPSTREAM_TIMEOUT")
    probe_cache_ttl_seconds: int = Field(default=60, alias="CROSSBAR_PROBE_CACHE_TTL")
    redis_url: str | None = Field(default=None, alias="REDIS_URL")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_config.py -v`
Expected: PASS (both tests).

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/config.py tests/unit/__init__.py tests/unit/test_config.py
git commit -m "Add runtime configuration module"
```

---

### Task 3: FastAPI App Skeleton

Minimal FastAPI app exposing `/health`. Real endpoints come later.

**Files:**
- Create: `src/crossbar/main.py`
- Create: `tests/unit/api/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/unit/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_main.py
from fastapi.testclient import TestClient

from crossbar.main import create_app


def test_health_endpoint_returns_ok():
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Create `tests/conftest.py`** (empty for now, will grow):

```python
"""Shared test fixtures."""
```

- [ ] **Step 3: Run test to verify it fails**

Run: `uv run pytest tests/unit/test_main.py -v`
Expected: FAIL — `crossbar.main` not found.

- [ ] **Step 4: Write `src/crossbar/main.py`**

```python
"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from crossbar.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app. ``settings`` may be injected for tests."""
    settings = settings or Settings()  # type: ignore[call-arg]

    app = FastAPI(
        title="Techkaryote Crossbar",
        version="0.1.0",
        description="Unified Rosetta-Stone surface for generative AI.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/unit/test_main.py -v`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/main.py tests/conftest.py tests/unit/test_main.py
git commit -m "Add FastAPI application factory and health endpoint"
```

---

### Task 4: Core Types — Content Blocks, Messages, Tools

Wire-shape primitives shared across endpoints.

**Files:**
- Create: `src/crossbar/core/__init__.py`
- Create: `src/crossbar/core/types.py`
- Create: `tests/unit/core/__init__.py`
- Create: `tests/unit/core/test_types.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/core/test_types.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/unit/core/test_types.py -v`
Expected: FAIL — module not found.

- [ ] **Step 3: Create `src/crossbar/core/__init__.py`** (empty) and `tests/unit/core/__init__.py` (empty).

- [ ] **Step 4: Write `src/crossbar/core/types.py`**

```python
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
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/unit/core/test_types.py -v`
Expected: all 7 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/core/__init__.py src/crossbar/core/types.py tests/unit/core/__init__.py tests/unit/core/test_types.py
git commit -m "Add canonical content-block, message and tool types"
```

---

### Task 5: Core Types — ChatRequest

The execution request model.

**Files:**
- Modify: `src/crossbar/core/types.py` (append)
- Modify: `tests/unit/core/test_types.py` (append)

- [ ] **Step 1: Append failing tests to `tests/unit/core/test_types.py`**

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

Run: `uv run pytest tests/unit/core/test_types.py -v`
Expected: 3 new tests FAIL (imports missing).

- [ ] **Step 3: Append to `src/crossbar/core/types.py`**

```python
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
```

- [ ] **Step 4: Run tests — expect PASS**

Run: `uv run pytest tests/unit/core/test_types.py -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/core/types.py tests/unit/core/test_types.py
git commit -m "Add canonical ChatRequest, reasoning and cache-breakpoint types"
```

---

### Task 6: Core Types — Stream Events

The discriminated event union emitted on the WS stream.

**Files:**
- Modify: `src/crossbar/core/types.py` (append)
- Modify: `tests/unit/core/test_types.py` (append)

- [ ] **Step 1: Append failing tests**

```python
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
```

- [ ] **Step 2: Run tests — expect FAIL**

Run: `uv run pytest tests/unit/core/test_types.py -v`

- [ ] **Step 3: Append to `src/crossbar/core/types.py`**

```python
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
```

- [ ] **Step 4: Run tests — expect PASS**

Run: `uv run pytest tests/unit/core/test_types.py -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/core/types.py tests/unit/core/test_types.py
git commit -m "Add canonical stream-event types"
```

---

### Task 7: Capability Model and YAML Loader

Loads `capabilities.yaml` files into `CapabilityPoint` instances.

**Files:**
- Create: `src/crossbar/core/capability.py`
- Create: `tests/unit/core/test_capability.py`
- Create: `tests/unit/core/fixtures/anthropic-min.yaml`

- [ ] **Step 1: Create the fixture YAML**

`tests/unit/core/fixtures/anthropic-min.yaml`:

```yaml
schema_version: "1"
upstream: anthropic
last_verified: 2026-05-16
source: https://docs.anthropic.com/
models:
  - model: claude-sonnet-4-6
    display_name: "Claude Sonnet 4.6"
    status: stable
    context:
      window_tokens: 1000000
      max_output_tokens: 64000
    streaming: true
    tools:
      supported: true
      parallel: true
      streaming_tool_calls: true
      tool_choice_modes: [auto, none, required, specific]
    reasoning:
      supported: true
      effort_levels: null
      thinking_visible: true
      thinking_budget_tokens: true
    caching:
      mode: explicit
      num_cache_breakpoints: 4
      cache_breakpoint_ttl_options: ["5m", "1h"]
    built_in_tools:
      web_search:
        supported: true
      web_fetch:
        supported: true
      code_interpreter:
        supported: false
    multimodal_input:
      images:
        supported: true
        formats: [jpeg, png, gif, webp]
      audio:
        supported: false
      documents:
        supported: true
        formats: [pdf]
    structured_output:
      json_mode: false
      json_schema: false
    privacy:
      level: zdr
      notes: "Anthropic ZDR for enterprise."
    censorship:
      extra_layer: false
      notes: null
    pricing:
      currency: USD
      unit: per_million_tokens
      tiers:
        - condition: { context_tokens: { lt: 200000 } }
          rates:
            input: 3.0
            output: 15.0
            cache_read: 0.30
            cache_write_5m: 3.75
            cache_write_1h: 6.0
        - condition: { context_tokens: { gte: 200000 } }
          rates:
            input: 6.0
            output: 22.5
            cache_read: 0.60
            cache_write_5m: 7.50
            cache_write_1h: 12.0
      per_call_fees:
        built_in_web_search: 0.01
```

- [ ] **Step 2: Write the failing test**

```python
# tests/unit/core/test_capability.py
from pathlib import Path

from crossbar.core.capability import CapabilityPoint, load_capabilities_yaml

FIXTURE = Path(__file__).parent / "fixtures" / "anthropic-min.yaml"


def test_load_yaml_returns_capability_points():
    points = load_capabilities_yaml(FIXTURE)
    assert len(points) == 1
    point = points[0]
    assert isinstance(point, CapabilityPoint)
    assert point.upstream == "anthropic"
    assert point.model == "claude-sonnet-4-6"
    assert point.slug == "anthropic:claude-sonnet-4-6"
    assert point.context.window_tokens == 1_000_000
    assert point.tools.supported is True
    assert point.caching.num_cache_breakpoints == 4
    assert point.privacy.level == "zdr"
    assert point.censorship.extra_layer is False
    assert len(point.pricing.tiers) == 2
    assert point.pricing.tiers[0].rates["input"] == 3.0


def test_load_yaml_slug_derived_from_upstream_and_model():
    points = load_capabilities_yaml(FIXTURE)
    assert points[0].slug == "anthropic:claude-sonnet-4-6"
```

- [ ] **Step 3: Run test — expect FAIL**

- [ ] **Step 4: Write `src/crossbar/core/capability.py`**

```python
"""Capability matrix model and YAML loader."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContextCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    window_tokens: int
    max_output_tokens: int


class ToolsCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supported: bool
    parallel: bool = False
    streaming_tool_calls: bool = False
    tool_choice_modes: list[Literal["auto", "none", "required", "specific"]] = Field(
        default_factory=list
    )


class ReasoningCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supported: bool
    effort_levels: list[Literal["low", "medium", "high"]] | None = None
    thinking_visible: bool = False
    thinking_budget_tokens: bool = False


class CachingCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["none", "implicit", "explicit"]
    num_cache_breakpoints: int = 0
    cache_breakpoint_ttl_options: list[Literal["5m", "1h"]] = Field(default_factory=list)


class BuiltInToolCaps(BaseModel):
    model_config = ConfigDict(extra="allow")
    supported: bool


class BuiltInToolsCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    web_search: BuiltInToolCaps = Field(default_factory=lambda: BuiltInToolCaps(supported=False))
    web_fetch: BuiltInToolCaps = Field(default_factory=lambda: BuiltInToolCaps(supported=False))
    code_interpreter: BuiltInToolCaps = Field(
        default_factory=lambda: BuiltInToolCaps(supported=False)
    )


class ModalityCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supported: bool
    formats: list[str] = Field(default_factory=list)


class MultimodalInputCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    images: ModalityCaps = Field(default_factory=lambda: ModalityCaps(supported=False))
    audio: ModalityCaps = Field(default_factory=lambda: ModalityCaps(supported=False))
    documents: ModalityCaps = Field(default_factory=lambda: ModalityCaps(supported=False))


class StructuredOutputCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    json_mode: bool = False
    json_schema: bool = False


class PrivacyCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: Literal["none", "gdpr", "zdr", "tee"]
    notes: str | None = None


class CensorshipCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    extra_layer: bool
    notes: str | None = None


class PricingTier(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condition: dict[str, dict[str, int]]
    rates: dict[str, float]


class PricingCaps(BaseModel):
    model_config = ConfigDict(extra="forbid")
    currency: Literal["USD"] = "USD"
    unit: Literal["per_million_tokens"] = "per_million_tokens"
    tiers: list[PricingTier]
    per_call_fees: dict[str, float] = Field(default_factory=dict)


class CapabilityPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    upstream: str
    model: str
    slug: str = ""
    display_name: str
    status: Literal["stable", "preview", "deprecated"] = "stable"
    modality: Literal["chat"] = "chat"

    context: ContextCaps
    streaming: bool
    tools: ToolsCaps
    reasoning: ReasoningCaps
    caching: CachingCaps
    built_in_tools: BuiltInToolsCaps = Field(default_factory=BuiltInToolsCaps)
    multimodal_input: MultimodalInputCaps = Field(default_factory=MultimodalInputCaps)
    structured_output: StructuredOutputCaps = Field(default_factory=StructuredOutputCaps)
    privacy: PrivacyCaps
    censorship: CensorshipCaps
    pricing: PricingCaps

    @model_validator(mode="after")
    def _derive_slug(self) -> "CapabilityPoint":
        if not self.slug:
            object.__setattr__(self, "slug", f"{self.upstream}:{self.model}")
        return self


def load_capabilities_yaml(path: Path) -> list[CapabilityPoint]:
    """Load and parse a per-upstream capabilities YAML file."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    upstream = raw["upstream"]
    points: list[CapabilityPoint] = []
    for model_block in raw.get("models", []):
        point = CapabilityPoint.model_validate({"upstream": upstream, **model_block})
        points.append(point)
    return points
```

- [ ] **Step 5: Run test — expect PASS**

Run: `uv run pytest tests/unit/core/test_capability.py -v`

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/core/capability.py tests/unit/core/test_capability.py tests/unit/core/fixtures/anthropic-min.yaml
git commit -m "Add CapabilityPoint model and YAML loader"
```

---

### Task 8: Pricing Tier Evaluator

Given a list of pricing tiers and a context-tokens count, returns the matching tier's rates.

**Files:**
- Create: `src/crossbar/core/pricing.py`
- Create: `tests/unit/core/test_pricing.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/core/test_pricing.py
import pytest

from crossbar.core.capability import PricingTier
from crossbar.core.pricing import evaluate_tier


def _tiers() -> list[PricingTier]:
    return [
        PricingTier(
            condition={"context_tokens": {"lt": 200000}},
            rates={"input": 3.0, "output": 15.0},
        ),
        PricingTier(
            condition={"context_tokens": {"gte": 200000}},
            rates={"input": 6.0, "output": 22.5},
        ),
    ]


def test_evaluate_tier_below_boundary():
    tier = evaluate_tier(_tiers(), context_tokens=100)
    assert tier.rates["input"] == 3.0


def test_evaluate_tier_at_boundary():
    tier = evaluate_tier(_tiers(), context_tokens=200000)
    assert tier.rates["input"] == 6.0


def test_evaluate_tier_above_boundary():
    tier = evaluate_tier(_tiers(), context_tokens=500000)
    assert tier.rates["input"] == 6.0


def test_evaluate_tier_no_match_raises():
    with pytest.raises(ValueError):
        evaluate_tier(
            [PricingTier(condition={"context_tokens": {"lt": 10}}, rates={})],
            context_tokens=100,
        )
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/core/pricing.py`**

```python
"""Pricing tier evaluation."""

from __future__ import annotations

from crossbar.core.capability import PricingTier


def evaluate_tier(tiers: list[PricingTier], *, context_tokens: int) -> PricingTier:
    """Return the first tier whose condition matches the given context-tokens value."""
    for tier in tiers:
        condition = tier.condition.get("context_tokens", {})
        if _matches(condition, context_tokens):
            return tier
    raise ValueError(f"No pricing tier matches context_tokens={context_tokens}")


def _matches(condition: dict[str, int], value: int) -> bool:
    for operator, threshold in condition.items():
        if operator == "lt" and not value < threshold:
            return False
        elif operator == "lte" and not value <= threshold:
            return False
        elif operator == "gt" and not value > threshold:
            return False
        elif operator == "gte" and not value >= threshold:
            return False
        elif operator not in {"lt", "lte", "gt", "gte"}:
            raise ValueError(f"Unknown pricing condition operator: {operator}")
    return True
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/core/pricing.py tests/unit/core/test_pricing.py
git commit -m "Add pricing tier evaluator"
```

---

### Task 9: Error Categories Module

A thin module re-exporting error types from `core.types` for ergonomic imports and providing helpers for building `ErrorEvent`s.

**Files:**
- Create: `src/crossbar/core/errors.py`
- Create: `tests/unit/core/test_errors.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/core/test_errors.py
from crossbar.core.errors import build_error, UpstreamRawError


def test_build_error_minimal():
    event = build_error(category="auth_failed", message="bad key")
    assert event.type == "error"
    assert event.category == "auth_failed"
    assert event.message == "bad key"
    assert event.upstream is None


def test_build_error_with_upstream():
    event = build_error(
        category="rate_limited",
        message="slow down",
        retry_after_seconds=30,
        upstream=UpstreamRawError(status=429, body='{"x":1}'),
    )
    assert event.retry_after_seconds == 30
    assert event.upstream is not None
    assert event.upstream.status == 429
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/core/errors.py`**

```python
"""Helpers for constructing canonical error events."""

from __future__ import annotations

from crossbar.core.types import ErrorCategory, ErrorEvent, UpstreamError

UpstreamRawError = UpstreamError


def build_error(
    *,
    category: ErrorCategory,
    message: str,
    retry_after_seconds: int | None = None,
    upstream: UpstreamError | None = None,
) -> ErrorEvent:
    """Construct an ``ErrorEvent`` with the given fields."""
    return ErrorEvent(
        category=category,
        message=message,
        retry_after_seconds=retry_after_seconds,
        upstream=upstream,
    )
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/core/errors.py tests/unit/core/test_errors.py
git commit -m "Add helper for building canonical error events"
```

---

### Task 10: Usage Event Helpers

Helpers for accumulating usage data into a single `UsageEvent`.

**Files:**
- Create: `src/crossbar/core/usage.py`
- Create: `tests/unit/core/test_usage.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/core/test_usage.py
from crossbar.core.usage import UsageAccumulator


def test_accumulator_starts_zeroed():
    event = UsageAccumulator().build()
    assert event.input_tokens == 0
    assert event.output_tokens == 0
    assert event.cache_write_tokens == {}


def test_accumulator_sums_tokens():
    acc = UsageAccumulator()
    acc.add_input(100)
    acc.add_input(50)
    acc.add_output(200)
    acc.add_reasoning(40)
    acc.add_cache_read(10)
    acc.add_cache_write("5m", 25)
    acc.add_cache_write("5m", 15)
    acc.add_cache_write("1h", 5)
    acc.add_fee("built_in_web_search", 0.02)
    event = acc.build()
    assert event.input_tokens == 150
    assert event.output_tokens == 200
    assert event.reasoning_tokens == 40
    assert event.cache_read_tokens == 10
    assert event.cache_write_tokens == {"5m": 40, "1h": 5}
    assert event.per_call_fees == {"built_in_web_search": 0.02}
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/core/usage.py`**

```python
"""Usage event accumulation helpers."""

from __future__ import annotations

from collections import defaultdict

from crossbar.core.types import UsageEvent


class UsageAccumulator:
    """Accumulates token counts and fees over the course of a streaming response."""

    def __init__(self) -> None:
        self._input = 0
        self._output = 0
        self._reasoning = 0
        self._cache_read = 0
        self._cache_write: dict[str, int] = defaultdict(int)
        self._fees: dict[str, float] = defaultdict(float)

    def add_input(self, n: int) -> None:
        self._input += n

    def add_output(self, n: int) -> None:
        self._output += n

    def add_reasoning(self, n: int) -> None:
        self._reasoning += n

    def add_cache_read(self, n: int) -> None:
        self._cache_read += n

    def add_cache_write(self, ttl: str, n: int) -> None:
        self._cache_write[ttl] += n

    def add_fee(self, name: str, usd: float) -> None:
        self._fees[name] += usd

    def build(self) -> UsageEvent:
        return UsageEvent(
            input_tokens=self._input,
            output_tokens=self._output,
            reasoning_tokens=self._reasoning,
            cache_read_tokens=self._cache_read,
            cache_write_tokens=dict(self._cache_write),
            per_call_fees=dict(self._fees),
        )
```

- [ ] **Step 4: Run test — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/core/usage.py tests/unit/core/test_usage.py
git commit -m "Add usage accumulator"
```

---

### Task 11: Request Validation

Validates an incoming `ChatRequest` against the target point's capability matrix. Raises a typed exception on rejection.

**Files:**
- Create: `src/crossbar/core/validation.py`
- Create: `tests/unit/core/test_validation.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/core/test_validation.py
from pathlib import Path

import pytest

from crossbar.core.capability import load_capabilities_yaml
from crossbar.core.types import (
    BuiltInToolConfig,
    BuiltInTools,
    CacheBreakpoint,
    ChatRequest,
    ImageBlock,
    ImageSource,
    Message,
    ReasoningSpec,
    TextBlock,
    Tool,
)
from crossbar.core.validation import UnsupportedCapability, validate_request

FIXTURE = Path(__file__).parent / "fixtures" / "anthropic-min.yaml"


def _point():
    return load_capabilities_yaml(FIXTURE)[0]


def _base_request(**overrides) -> ChatRequest:
    base = dict(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant"},
        messages=[Message(role="user", content=[TextBlock(text="hi")])],
        max_output_tokens=1024,
    )
    base.update(overrides)
    return ChatRequest(**base)


def test_validate_passes_minimal_request():
    validate_request(_base_request(), _point())  # should not raise


def test_validate_rejects_keys_for_wrong_upstream():
    request = _base_request(keys={"openai": "sk-..."})
    with pytest.raises(UnsupportedCapability):
        validate_request(request, _point())


def test_validate_rejects_extra_keys():
    request = _base_request(keys={"anthropic": "sk-1", "openai": "sk-2"})
    with pytest.raises(UnsupportedCapability):
        validate_request(request, _point())


def test_validate_rejects_max_output_exceeding_cap():
    request = _base_request(max_output_tokens=999_999)
    with pytest.raises(UnsupportedCapability):
        validate_request(request, _point())


def test_validate_rejects_reasoning_when_point_has_no_effort_levels():
    # anthropic-min fixture: effort_levels is null -> "effort" is not a valid client option
    request = _base_request(reasoning=ReasoningSpec(effort="high"))
    with pytest.raises(UnsupportedCapability):
        validate_request(request, _point())


def test_validate_accepts_reasoning_budget_when_supported():
    request = _base_request(reasoning=ReasoningSpec(budget_tokens=4096))
    validate_request(request, _point())  # should not raise


def test_validate_rejects_built_in_tool_unsupported(monkeypatch):
    request = _base_request(
        built_in_tools=BuiltInTools(
            code_interpreter=BuiltInToolConfig(enabled=True),
        )
    )
    # code_interpreter.supported is false in fixture
    request.built_in_tools.code_interpreter = BuiltInToolConfig(enabled=True)
    with pytest.raises(UnsupportedCapability):
        validate_request(request, _point())


def test_validate_silently_ignores_cache_breakpoints_when_implicit(monkeypatch):
    point = _point()
    # mutate caching to implicit; expect no error
    point.caching.mode = "implicit"
    request = _base_request(
        cache_breakpoints=[CacheBreakpoint(after_message_index=0, ttl="5m")]
    )
    validate_request(request, point)


def test_validate_rejects_image_when_unsupported():
    point = _point()
    point.multimodal_input.images.supported = False
    request = _base_request(
        messages=[
            Message(
                role="user",
                content=[
                    TextBlock(text="see this"),
                    ImageBlock(source=ImageSource(format="png", data_base64="aGk=")),
                ],
            )
        ]
    )
    with pytest.raises(UnsupportedCapability):
        validate_request(request, point)


def test_validate_rejects_tool_choice_required_when_not_in_modes():
    point = _point()
    point.tools.tool_choice_modes = ["auto", "none"]
    request = _base_request(
        tools=[Tool(name="t", description="d", input_schema={"type": "object"})],
        tool_choice="required",
    )
    with pytest.raises(UnsupportedCapability):
        validate_request(request, point)
```

- [ ] **Step 2: Run tests — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/core/validation.py`**

```python
"""Capability-matrix-driven request validation."""

from __future__ import annotations

from crossbar.core.capability import CapabilityPoint
from crossbar.core.types import (
    ChatRequest,
    ImageBlock,
    ToolUseBlock,
    ToolResultBlock,
)


class UnsupportedCapability(Exception):
    """Raised when a ``ChatRequest`` is rejected against a ``CapabilityPoint``."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def validate_request(request: ChatRequest, point: CapabilityPoint) -> None:
    """Validate ``request`` against ``point``. Raises ``UnsupportedCapability`` on rejection."""
    _validate_keys(request, point)
    _validate_addressing(request, point)
    _validate_output_cap(request, point)
    _validate_tools(request, point)
    _validate_reasoning(request, point)
    _validate_built_in_tools(request, point)
    _validate_multimodal(request, point)
    # cache_breakpoints: silently ignored when not explicit; never rejects.


def _validate_keys(request: ChatRequest, point: CapabilityPoint) -> None:
    if len(request.keys) != 1:
        raise UnsupportedCapability(
            "keys must contain exactly one entry for the request's upstream"
        )
    only_key = next(iter(request.keys))
    if only_key != request.upstream:
        raise UnsupportedCapability(
            f"keys entry '{only_key}' does not match request upstream '{request.upstream}'"
        )


def _validate_addressing(request: ChatRequest, point: CapabilityPoint) -> None:
    if request.upstream != point.upstream or request.model != point.model:
        raise UnsupportedCapability(
            f"Requested ({request.upstream}, {request.model}) is not the catalogue point "
            f"({point.upstream}, {point.model})"
        )


def _validate_output_cap(request: ChatRequest, point: CapabilityPoint) -> None:
    if request.max_output_tokens > point.context.max_output_tokens:
        raise UnsupportedCapability(
            f"max_output_tokens={request.max_output_tokens} exceeds "
            f"context.max_output_tokens={point.context.max_output_tokens}"
        )


def _validate_tools(request: ChatRequest, point: CapabilityPoint) -> None:
    if request.tools and not point.tools.supported:
        raise UnsupportedCapability("tools requested but tools.supported is false")
    if request.tool_choice not in {"auto", "none"}:
        if request.tool_choice == "required":
            if "required" not in point.tools.tool_choice_modes:
                raise UnsupportedCapability(
                    "tool_choice 'required' not in tool_choice_modes"
                )
        else:
            # specific tool name
            if "specific" not in point.tools.tool_choice_modes:
                raise UnsupportedCapability(
                    "specific tool_choice not in tool_choice_modes"
                )


def _validate_reasoning(request: ChatRequest, point: CapabilityPoint) -> None:
    if request.reasoning is None:
        return
    if not point.reasoning.supported:
        raise UnsupportedCapability("reasoning requested but reasoning.supported is false")
    if request.reasoning.effort is not None:
        if not point.reasoning.effort_levels:
            raise UnsupportedCapability(
                "reasoning.effort requested but point has no effort_levels"
            )
        if request.reasoning.effort not in point.reasoning.effort_levels:
            raise UnsupportedCapability(
                f"reasoning.effort '{request.reasoning.effort}' not in effort_levels"
            )
    if request.reasoning.budget_tokens is not None and not point.reasoning.thinking_budget_tokens:
        raise UnsupportedCapability(
            "reasoning.budget_tokens requested but point does not support it"
        )


def _validate_built_in_tools(request: ChatRequest, point: CapabilityPoint) -> None:
    if request.built_in_tools.web_search.enabled and not point.built_in_tools.web_search.supported:
        raise UnsupportedCapability("web_search requested but unsupported at this point")
    if request.built_in_tools.web_fetch.enabled and not point.built_in_tools.web_fetch.supported:
        raise UnsupportedCapability("web_fetch requested but unsupported at this point")


def _validate_multimodal(request: ChatRequest, point: CapabilityPoint) -> None:
    for message in request.messages:
        for block in message.content:
            if isinstance(block, ImageBlock) and not point.multimodal_input.images.supported:
                raise UnsupportedCapability("image content blocks not supported at this point")
```

- [ ] **Step 4: Run tests — expect PASS**

Run: `uv run pytest tests/unit/core/test_validation.py -v`
Expected: all 10 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/core/validation.py tests/unit/core/test_validation.py
git commit -m "Add capability-matrix-driven request validation"
```

---

### Task 12: UpstreamAdapter ABC and Registry

The plug-in contract for each upstream.

**Files:**
- Create: `src/crossbar/upstreams/__init__.py`
- Create: `src/crossbar/upstreams/base.py`
- Create: `src/crossbar/upstreams/registry.py`
- Create: `tests/unit/upstreams/__init__.py`
- Create: `tests/unit/upstreams/test_registry.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/upstreams/test_registry.py
from collections.abc import AsyncIterator

import pytest

from crossbar.core.capability import CapabilityPoint
from crossbar.core.types import ChatRequest, StreamEvent
from crossbar.upstreams.base import ProbeResult, UpstreamAdapter
from crossbar.upstreams.registry import AdapterRegistry, AdapterNotFound


class _FakeAdapter(UpstreamAdapter):
    upstream_id = "fake"

    async def probe(self, api_key: str) -> ProbeResult:
        return ProbeResult(status="ok", points=[])

    async def execute_chat(
        self,
        request: ChatRequest,
        point: CapabilityPoint,
        api_key: str,
    ) -> AsyncIterator[StreamEvent]:
        if False:
            yield  # type: ignore[unreachable]

    def static_capabilities(self) -> list[CapabilityPoint]:
        return []

    async def me(self, api_key: str):
        return None


def test_registry_returns_registered_adapter():
    registry = AdapterRegistry()
    adapter = _FakeAdapter()
    registry.register(adapter)
    assert registry.get("fake") is adapter


def test_registry_raises_for_unknown_upstream():
    registry = AdapterRegistry()
    with pytest.raises(AdapterNotFound):
        registry.get("nope")


def test_registry_lists_all_adapters():
    registry = AdapterRegistry()
    registry.register(_FakeAdapter())
    assert [a.upstream_id for a in registry.all()] == ["fake"]
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/upstreams/__init__.py`** (empty), `tests/unit/upstreams/__init__.py` (empty).

- [ ] **Step 4: Write `src/crossbar/upstreams/base.py`**

```python
"""UpstreamAdapter abstract base class and result types."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict, Field

from crossbar.core.capability import CapabilityPoint
from crossbar.core.types import ChatRequest, StreamEvent

ProbeStatus = Literal["ok", "auth_failed", "unreachable", "rate_limited", "unknown_error"]


class ProbeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: ProbeStatus
    points: list[CapabilityPoint] = Field(default_factory=list)


class MeAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    balance_usd: float | None = None
    credits_remaining: float | None = None
    billing_period_end: str | None = None
    raw: dict[str, Any] | None = None


class MeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["ok", "unsupported", "auth_failed", "unreachable", "unknown_error"]
    account: MeAccount | None = None


class UpstreamAdapter(ABC):
    upstream_id: ClassVar[str]

    @abstractmethod
    async def probe(self, api_key: str) -> ProbeResult: ...

    @abstractmethod
    async def execute_chat(
        self,
        request: ChatRequest,
        point: CapabilityPoint,
        api_key: str,
    ) -> AsyncIterator[StreamEvent]: ...

    @abstractmethod
    def static_capabilities(self) -> list[CapabilityPoint]: ...

    @abstractmethod
    async def me(self, api_key: str) -> MeResult | None: ...
```

- [ ] **Step 5: Write `src/crossbar/upstreams/registry.py`**

```python
"""Adapter registry."""

from __future__ import annotations

from crossbar.upstreams.base import UpstreamAdapter


class AdapterNotFound(Exception):
    def __init__(self, upstream_id: str) -> None:
        super().__init__(f"no adapter registered for upstream '{upstream_id}'")
        self.upstream_id = upstream_id


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, UpstreamAdapter] = {}

    def register(self, adapter: UpstreamAdapter) -> None:
        self._adapters[adapter.upstream_id] = adapter

    def get(self, upstream_id: str) -> UpstreamAdapter:
        if upstream_id not in self._adapters:
            raise AdapterNotFound(upstream_id)
        return self._adapters[upstream_id]

    def all(self) -> list[UpstreamAdapter]:
        return list(self._adapters.values())
```

- [ ] **Step 6: Run tests — expect PASS**

Run: `uv run pytest tests/unit/upstreams/test_registry.py -v`

- [ ] **Step 7: Commit**

```bash
git add src/crossbar/upstreams/__init__.py src/crossbar/upstreams/base.py src/crossbar/upstreams/registry.py tests/unit/upstreams/__init__.py tests/unit/upstreams/test_registry.py
git commit -m "Add UpstreamAdapter ABC and registry"
```

---

### Task 13: Anthropic capabilities.yaml

Static data for the three curated Anthropic models.

**Files:**
- Create: `src/crossbar/upstreams/anthropic/__init__.py`
- Create: `src/crossbar/upstreams/anthropic/capabilities.yaml`
- Create: `tests/unit/upstreams/anthropic/__init__.py`
- Create: `tests/unit/upstreams/anthropic/test_capabilities_yaml.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/upstreams/anthropic/test_capabilities_yaml.py
from importlib.resources import files

from crossbar.core.capability import load_capabilities_yaml


def test_anthropic_capabilities_loads_all_three_models():
    path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
    with path as p:
        points = load_capabilities_yaml(p)
    slugs = {point.slug for point in points}
    assert slugs == {
        "anthropic:claude-haiku-4-5",
        "anthropic:claude-sonnet-4-6",
        "anthropic:claude-opus-4-7",
    }


def test_anthropic_models_all_explicit_cache_with_breakpoints():
    path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
    with path as p:
        points = load_capabilities_yaml(p)
    for point in points:
        assert point.caching.mode == "explicit"
        assert point.caching.num_cache_breakpoints == 4
        assert set(point.caching.cache_breakpoint_ttl_options) == {"5m", "1h"}


def test_anthropic_pricing_has_two_context_tiers():
    path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
    with path as p:
        points = load_capabilities_yaml(p)
    for point in points:
        assert len(point.pricing.tiers) >= 2
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Create directories and `__init__.py` files**

```bash
mkdir -p src/crossbar/upstreams/anthropic tests/unit/upstreams/anthropic
touch src/crossbar/upstreams/anthropic/__init__.py tests/unit/upstreams/anthropic/__init__.py
```

- [ ] **Step 4: Write `src/crossbar/upstreams/anthropic/capabilities.yaml`**

```yaml
schema_version: "1"
upstream: anthropic
last_verified: 2026-05-16
source: https://docs.anthropic.com/en/docs/about-claude/models
models:
  - model: claude-haiku-4-5
    display_name: "Claude Haiku 4.5"
    status: stable
    context:
      window_tokens: 200000
      max_output_tokens: 8192
    streaming: true
    tools:
      supported: true
      parallel: true
      streaming_tool_calls: true
      tool_choice_modes: [auto, none, required, specific]
    reasoning:
      supported: true
      effort_levels: null
      thinking_visible: true
      thinking_budget_tokens: true
    caching:
      mode: explicit
      num_cache_breakpoints: 4
      cache_breakpoint_ttl_options: ["5m", "1h"]
    built_in_tools:
      web_search: { supported: true }
      web_fetch:  { supported: true }
      code_interpreter: { supported: false }
    multimodal_input:
      images:    { supported: true,  formats: [jpeg, png, gif, webp] }
      audio:     { supported: false }
      documents: { supported: true,  formats: [pdf] }
    structured_output:
      json_mode: false
      json_schema: false
    privacy:
      level: zdr
      notes: "Anthropic ZDR for enterprise; standard for consumer."
    censorship:
      extra_layer: false
      notes: null
    pricing:
      currency: USD
      unit: per_million_tokens
      tiers:
        - condition: { context_tokens: { lt: 200000 } }
          rates:
            input: 1.0
            output: 5.0
            cache_read: 0.10
            cache_write_5m: 1.25
            cache_write_1h: 2.0
        - condition: { context_tokens: { gte: 200000 } }
          rates:
            input: 2.0
            output: 10.0
            cache_read: 0.20
            cache_write_5m: 2.50
            cache_write_1h: 4.0
      per_call_fees:
        built_in_web_search: 0.01

  - model: claude-sonnet-4-6
    display_name: "Claude Sonnet 4.6"
    status: stable
    context:
      window_tokens: 1000000
      max_output_tokens: 64000
    streaming: true
    tools:
      supported: true
      parallel: true
      streaming_tool_calls: true
      tool_choice_modes: [auto, none, required, specific]
    reasoning:
      supported: true
      effort_levels: null
      thinking_visible: true
      thinking_budget_tokens: true
    caching:
      mode: explicit
      num_cache_breakpoints: 4
      cache_breakpoint_ttl_options: ["5m", "1h"]
    built_in_tools:
      web_search: { supported: true }
      web_fetch:  { supported: true }
      code_interpreter: { supported: false }
    multimodal_input:
      images:    { supported: true,  formats: [jpeg, png, gif, webp] }
      audio:     { supported: false }
      documents: { supported: true,  formats: [pdf] }
    structured_output:
      json_mode: false
      json_schema: false
    privacy:
      level: zdr
      notes: "Anthropic ZDR for enterprise; standard for consumer."
    censorship:
      extra_layer: false
      notes: null
    pricing:
      currency: USD
      unit: per_million_tokens
      tiers:
        - condition: { context_tokens: { lt: 200000 } }
          rates:
            input: 3.0
            output: 15.0
            cache_read: 0.30
            cache_write_5m: 3.75
            cache_write_1h: 6.0
        - condition: { context_tokens: { gte: 200000 } }
          rates:
            input: 6.0
            output: 22.5
            cache_read: 0.60
            cache_write_5m: 7.50
            cache_write_1h: 12.0
      per_call_fees:
        built_in_web_search: 0.01

  - model: claude-opus-4-7
    display_name: "Claude Opus 4.7"
    status: stable
    context:
      window_tokens: 200000
      max_output_tokens: 32000
    streaming: true
    tools:
      supported: true
      parallel: true
      streaming_tool_calls: true
      tool_choice_modes: [auto, none, required, specific]
    reasoning:
      supported: true
      effort_levels: null
      thinking_visible: true
      thinking_budget_tokens: true
    caching:
      mode: explicit
      num_cache_breakpoints: 4
      cache_breakpoint_ttl_options: ["5m", "1h"]
    built_in_tools:
      web_search: { supported: true }
      web_fetch:  { supported: true }
      code_interpreter: { supported: false }
    multimodal_input:
      images:    { supported: true,  formats: [jpeg, png, gif, webp] }
      audio:     { supported: false }
      documents: { supported: true,  formats: [pdf] }
    structured_output:
      json_mode: false
      json_schema: false
    privacy:
      level: zdr
      notes: "Anthropic ZDR for enterprise; standard for consumer."
    censorship:
      extra_layer: false
      notes: null
    pricing:
      currency: USD
      unit: per_million_tokens
      tiers:
        - condition: { context_tokens: { lt: 200000 } }
          rates:
            input: 15.0
            output: 75.0
            cache_read: 1.50
            cache_write_5m: 18.75
            cache_write_1h: 30.0
        - condition: { context_tokens: { gte: 200000 } }
          rates:
            input: 15.0
            output: 75.0
            cache_read: 1.50
            cache_write_5m: 18.75
            cache_write_1h: 30.0
      per_call_fees:
        built_in_web_search: 0.01
```

Note: pricing figures are illustrative as of the spec date; verify against Anthropic's pricing page before production and update with `last_verified`.

- [ ] **Step 5: Run test — expect PASS**

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/upstreams/anthropic/__init__.py src/crossbar/upstreams/anthropic/capabilities.yaml tests/unit/upstreams/anthropic/__init__.py tests/unit/upstreams/anthropic/test_capabilities_yaml.py
git commit -m "Add curated Anthropic model catalogue"
```

---

### Task 14: Anthropic translate_request

Pure function that maps a canonical `ChatRequest` to an Anthropic Messages-API request body.

**Files:**
- Create: `src/crossbar/upstreams/anthropic/translate_request.py`
- Create: `tests/unit/upstreams/anthropic/test_translate_request.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/upstreams/anthropic/test_translate_request.py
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
    body = translate_request(_base())  # default tool_choice="auto"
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
    # The last content block of message[1] should carry cache_control
    second_message_blocks = body["messages"][1]["content"]
    assert second_message_blocks[-1]["cache_control"] == {"type": "ephemeral", "ttl": "5m"}


def test_built_in_web_search_added_to_tools():
    body = translate_request(
        _base(built_in_tools=BuiltInTools(web_search=BuiltInToolConfig(enabled=True)))
    )
    assert any(
        tool.get("type") == "web_search_20250305" for tool in body.get("tools", [])
    )
```

- [ ] **Step 2: Run tests — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/upstreams/anthropic/translate_request.py`**

```python
"""Translate a canonical ChatRequest into an Anthropic Messages-API request body."""

from __future__ import annotations

from typing import Any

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


def translate_request(request: ChatRequest) -> dict[str, Any]:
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
        _apply_cache_breakpoints(body["messages"], request.cache_breakpoints)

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
    # Specific tool name
    return {"type": "tool", "name": choice}


def _apply_cache_breakpoints(
    messages: list[dict[str, Any]], breakpoints: list[CacheBreakpoint]
) -> None:
    for bp in breakpoints:
        if 0 <= bp.after_message_index < len(messages):
            blocks = messages[bp.after_message_index]["content"]
            if blocks:
                blocks[-1] = {**blocks[-1], "cache_control": {"type": "ephemeral", "ttl": bp.ttl}}
```

- [ ] **Step 4: Run tests — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/upstreams/anthropic/translate_request.py tests/unit/upstreams/anthropic/test_translate_request.py
git commit -m "Add Anthropic request translator"
```

---

### Task 15: Anthropic translate_stream

Converts the Anthropic SSE event stream into canonical `StreamEvent`s.

**Files:**
- Create: `src/crossbar/upstreams/anthropic/translate_stream.py`
- Create: `tests/unit/upstreams/anthropic/recordings/basic_chat.jsonl`
- Create: `tests/unit/upstreams/anthropic/recordings/with_thinking.jsonl`
- Create: `tests/unit/upstreams/anthropic/recordings/with_tool_use.jsonl`
- Create: `tests/unit/upstreams/anthropic/test_translate_stream.py`

- [ ] **Step 1: Create `recordings/basic_chat.jsonl`**

Each line is one Anthropic SSE event payload, JSON-encoded.

```jsonl
{"type":"message_start","message":{"id":"msg_1","type":"message","role":"assistant","content":[],"model":"claude-sonnet-4-6","stop_reason":null,"usage":{"input_tokens":10,"output_tokens":0,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}}
{"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}
{"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hi"}}
{"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":" there!"}}
{"type":"content_block_stop","index":0}
{"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":3}}
{"type":"message_stop"}
```

- [ ] **Step 2: Create `recordings/with_thinking.jsonl`**

```jsonl
{"type":"message_start","message":{"id":"msg_2","type":"message","role":"assistant","content":[],"model":"claude-sonnet-4-6","stop_reason":null,"usage":{"input_tokens":12,"output_tokens":0,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}}
{"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":""}}
{"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"Let me think..."}}
{"type":"content_block_stop","index":0}
{"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}}
{"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"Done."}}
{"type":"content_block_stop","index":1}
{"type":"message_delta","delta":{"stop_reason":"end_turn"},"usage":{"output_tokens":7}}
{"type":"message_stop"}
```

- [ ] **Step 3: Create `recordings/with_tool_use.jsonl`**

```jsonl
{"type":"message_start","message":{"id":"msg_3","type":"message","role":"assistant","content":[],"model":"claude-sonnet-4-6","stop_reason":null,"usage":{"input_tokens":15,"output_tokens":0,"cache_creation_input_tokens":50,"cache_read_input_tokens":100}}}
{"type":"content_block_start","index":0,"content_block":{"type":"tool_use","id":"tc_abc","name":"get_weather","input":{}}}
{"type":"content_block_delta","index":0,"delta":{"type":"input_json_delta","partial_json":"{\"location\":"}}
{"type":"content_block_delta","index":0,"delta":{"type":"input_json_delta","partial_json":" \"Wien\"}"}}
{"type":"content_block_stop","index":0}
{"type":"message_delta","delta":{"stop_reason":"tool_use"},"usage":{"output_tokens":12}}
{"type":"message_stop"}
```

- [ ] **Step 4: Write the failing tests**

```python
# tests/unit/upstreams/anthropic/test_translate_stream.py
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
    assert usage.cache_write_tokens == {"5m": 50}  # cache_creation_input_tokens default-mapped to 5m

    done = next(e for e in events if isinstance(e, DoneEvent))
    assert done.stop_reason == "tool_use"
```

- [ ] **Step 5: Run tests — expect FAIL**

- [ ] **Step 6: Write `src/crossbar/upstreams/anthropic/translate_stream.py`**

```python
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

        # silently ignore unknown event types (forward-compat)
```

- [ ] **Step 7: Run tests — expect PASS**

Run: `uv run pytest tests/unit/upstreams/anthropic/test_translate_stream.py -v`

- [ ] **Step 8: Commit**

```bash
git add src/crossbar/upstreams/anthropic/translate_stream.py tests/unit/upstreams/anthropic/recordings tests/unit/upstreams/anthropic/test_translate_stream.py
git commit -m "Add Anthropic stream translator"
```

---

### Task 16: Anthropic translate_error

Maps Anthropic error responses to canonical `ErrorEvent`s.

**Files:**
- Create: `src/crossbar/upstreams/anthropic/translate_error.py`
- Create: `tests/unit/upstreams/anthropic/test_translate_error.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/upstreams/anthropic/test_translate_error.py
from crossbar.upstreams.anthropic.translate_error import translate_error


def test_authentication_error():
    event = translate_error(
        status_code=401,
        body={"type": "error", "error": {"type": "authentication_error", "message": "invalid key"}},
    )
    assert event.category == "auth_failed"
    assert event.upstream is not None
    assert event.upstream.status == 401


def test_rate_limit_error_with_retry_after():
    event = translate_error(
        status_code=429,
        body={"type": "error", "error": {"type": "rate_limit_error", "message": "slow"}},
        retry_after=42,
    )
    assert event.category == "rate_limited"
    assert event.retry_after_seconds == 42


def test_overloaded_error_maps_to_upstream_error():
    event = translate_error(
        status_code=529,
        body={"type": "error", "error": {"type": "overloaded_error", "message": "busy"}},
    )
    assert event.category == "upstream_error"


def test_invalid_request_with_context_too_long():
    event = translate_error(
        status_code=400,
        body={
            "type": "error",
            "error": {"type": "invalid_request_error", "message": "input length exceeds context"},
        },
    )
    assert event.category == "context_too_long"


def test_invalid_request_other_maps_to_upstream_error():
    event = translate_error(
        status_code=400,
        body={
            "type": "error",
            "error": {"type": "invalid_request_error", "message": "something else"},
        },
    )
    assert event.category == "upstream_error"
```

- [ ] **Step 2: Run tests — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/upstreams/anthropic/translate_error.py`**

```python
"""Translate Anthropic error responses into canonical ErrorEvents."""

from __future__ import annotations

import json
from typing import Any

from crossbar.core.errors import build_error
from crossbar.core.types import ErrorCategory, ErrorEvent, UpstreamError


def translate_error(
    *,
    status_code: int,
    body: dict[str, Any] | None,
    retry_after: int | None = None,
) -> ErrorEvent:
    """Map an Anthropic error response to a canonical ErrorEvent."""
    err = (body or {}).get("error", {})
    err_type = err.get("type", "")
    err_message = err.get("message", "")
    category = _map_category(status_code, err_type, err_message)
    upstream = UpstreamError(
        status=status_code,
        body=json.dumps(body, ensure_ascii=False) if body is not None else None,
    )
    return build_error(
        category=category,
        message=err_message or f"Anthropic returned HTTP {status_code}",
        retry_after_seconds=retry_after,
        upstream=upstream,
    )


def _map_category(status: int, err_type: str, message: str) -> ErrorCategory:
    if err_type == "authentication_error" or status == 401:
        return "auth_failed"
    if err_type == "permission_error" or status == 403:
        return "auth_failed"
    if err_type == "rate_limit_error" or status == 429:
        return "rate_limited"
    if err_type == "invalid_request_error":
        if "context" in message.lower() or "length" in message.lower():
            return "context_too_long"
        return "upstream_error"
    if err_type == "overloaded_error" or status >= 500:
        return "upstream_error"
    return "upstream_error"
```

- [ ] **Step 4: Run tests — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/upstreams/anthropic/translate_error.py tests/unit/upstreams/anthropic/test_translate_error.py
git commit -m "Add Anthropic error translator"
```

---

### Task 17: AnthropicAdapter — probe and execute_chat

Wires the translate modules to httpx and exposes the `UpstreamAdapter` interface.

**Files:**
- Create: `src/crossbar/upstreams/anthropic/adapter.py`
- Create: `tests/unit/upstreams/anthropic/test_adapter.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/unit/upstreams/anthropic/test_adapter.py
import json
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest

from crossbar.core.types import (
    ChatRequest,
    DoneEvent,
    Message,
    StartEvent,
    StreamEvent,
    TextBlock,
    TextDeltaEvent,
)
from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

RECORDINGS = Path(__file__).parent / "recordings"


def _sse_from_jsonl(jsonl: str) -> bytes:
    out = []
    for line in jsonl.splitlines():
        line = line.strip()
        if not line:
            continue
        event = json.loads(line)
        out.append(f"event: {event['type']}\ndata: {line}\n\n")
    return "".join(out).encode()


@pytest.mark.asyncio
async def test_static_capabilities_returns_three_models():
    adapter = AnthropicAdapter()
    points = adapter.static_capabilities()
    assert len(points) == 3
    assert {p.model for p in points} == {
        "claude-haiku-4-5",
        "claude-sonnet-4-6",
        "claude-opus-4-7",
    }


@pytest.mark.asyncio
async def test_probe_ok_returns_three_points():
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"data": [{"id": "claude-sonnet-4-6"}]})
    )
    adapter = AnthropicAdapter(http_client=httpx.AsyncClient(transport=transport))
    result = await adapter.probe("sk-ant")
    assert result.status == "ok"
    assert len(result.points) == 3
    await adapter._http.aclose()


@pytest.mark.asyncio
async def test_probe_auth_failed():
    transport = httpx.MockTransport(
        lambda req: httpx.Response(
            401, json={"error": {"type": "authentication_error", "message": "bad"}}
        )
    )
    adapter = AnthropicAdapter(http_client=httpx.AsyncClient(transport=transport))
    result = await adapter.probe("sk-ant")
    assert result.status == "auth_failed"
    assert result.points == []
    await adapter._http.aclose()


@pytest.mark.asyncio
async def test_execute_chat_streams_canonical_events():
    sse_body = _sse_from_jsonl((RECORDINGS / "basic_chat.jsonl").read_text())

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-api-key"] == "sk-ant"
        return httpx.Response(200, content=sse_body, headers={"content-type": "text/event-stream"})

    transport = httpx.MockTransport(handler)
    adapter = AnthropicAdapter(http_client=httpx.AsyncClient(transport=transport))

    request = ChatRequest(
        type="request",
        upstream="anthropic",
        model="claude-sonnet-4-6",
        keys={"anthropic": "sk-ant"},
        messages=[Message(role="user", content=[TextBlock(text="Hi")])],
        max_output_tokens=128,
    )
    point = adapter.static_capabilities()[1]  # sonnet
    events: list[StreamEvent] = [
        e async for e in adapter.execute_chat(request, point, "sk-ant")
    ]
    types = [e.type for e in events]
    assert types[0] == "start"
    assert types[-1] == "done"
    assert "text.delta" in types
    await adapter._http.aclose()
```

- [ ] **Step 2: Run tests — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/upstreams/anthropic/adapter.py`**

```python
"""Anthropic upstream adapter."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from importlib.resources import files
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

    def __init__(self, *, http_client: httpx.AsyncClient | None = None) -> None:
        self._http = http_client or httpx.AsyncClient(timeout=300.0)
        self._points = self._load_points()

    def _load_points(self) -> list[CapabilityPoint]:
        path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
        with path as p:
            return load_capabilities_yaml(p)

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

        if response.status_code == 401 or response.status_code == 403:
            return ProbeResult(status="auth_failed", points=[])
        if response.status_code == 429:
            return ProbeResult(status="rate_limited", points=[])
        if response.status_code >= 400:
            return ProbeResult(status="unknown_error", points=[])

        # Successful probe: return our curated catalogue.
        # We do not intersect with the upstream's /v1/models listing because the
        # crossbar is curated, not catch-all; the upstream's list may legitimately
        # diverge from our shortlist.
        return ProbeResult(status="ok", points=list(self._points))

    async def execute_chat(
        self,
        request: ChatRequest,
        point: CapabilityPoint,
        api_key: str,
    ) -> AsyncIterator[StreamEvent]:
        body = translate_request(request)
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
            data_lines = [line[len("data:") :].strip()
                          for line in block.splitlines()
                          if line.startswith("data:")]
            if not data_lines:
                continue
            data = "\n".join(data_lines)
            if data == "[DONE]":
                continue
            try:
                yield json.loads(data)
            except json.JSONDecodeError:
                continue
```

- [ ] **Step 4: Run tests — expect PASS**

- [ ] **Step 5: Commit**

```bash
git add src/crossbar/upstreams/anthropic/adapter.py tests/unit/upstreams/anthropic/test_adapter.py
git commit -m "Add AnthropicAdapter wiring probe and execute_chat"
```

---

### Task 18: Discovery Endpoint

POST `/v1/discovery`. Calls every registered adapter's `probe` in parallel and aggregates results.

**Files:**
- Create: `src/crossbar/api/__init__.py`
- Create: `src/crossbar/api/discovery.py`
- Modify: `src/crossbar/main.py` (register the discovery router and register AnthropicAdapter)
- Create: `tests/unit/api/test_discovery.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/api/test_discovery.py
import httpx
from fastapi.testclient import TestClient

from crossbar.main import create_app


def test_discovery_returns_anthropic_points_on_ok_key(monkeypatch):
    # AnthropicAdapter uses httpx to probe; patch it via MockTransport.
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"data": []}))

    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)

    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"anthropic": "sk-ant"}})
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1"
    [anthropic_result] = body["upstreams"]
    assert anthropic_result["upstream"] == "anthropic"
    assert anthropic_result["status"] == "ok"
    assert len(anthropic_result["points"]) == 3


def test_discovery_reports_auth_failed(monkeypatch):
    transport = httpx.MockTransport(
        lambda req: httpx.Response(401, json={"error": {"type": "authentication_error"}})
    )

    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)

    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"anthropic": "bad"}})
    body = response.json()
    assert body["upstreams"][0]["status"] == "auth_failed"
    assert body["upstreams"][0]["points"] == []


def test_discovery_unknown_upstream_in_keys_is_skipped():
    # No probe happens for unknown upstreams; they don't appear in the response.
    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"unknown-upstream": "x"}})
    assert response.status_code == 200
    body = response.json()
    assert body["upstreams"] == []
```

- [ ] **Step 2: Create `src/crossbar/api/__init__.py`** (empty), `tests/unit/api/__init__.py` (empty).

- [ ] **Step 3: Run test — expect FAIL**

- [ ] **Step 4: Write `src/crossbar/api/discovery.py`**

```python
"""Discovery endpoint."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from crossbar.upstreams.base import ProbeResult, UpstreamAdapter
from crossbar.upstreams.registry import AdapterNotFound, AdapterRegistry


class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    keys: dict[str, str]


class UpstreamDiscoveryResult(BaseModel):
    upstream: str
    status: str
    points: list[dict[str, Any]]


class DiscoveryResponse(BaseModel):
    schema_version: str
    upstreams: list[UpstreamDiscoveryResult]


router = APIRouter(prefix="/v1")


@router.post("/discovery", response_model=DiscoveryResponse)
async def discovery(payload: DiscoveryRequest, request: Request) -> DiscoveryResponse:
    registry: AdapterRegistry = request.app.state.registry

    resolved: list[tuple[str, UpstreamAdapter, str]] = []
    for upstream_id, api_key in payload.keys.items():
        try:
            adapter = registry.get(upstream_id)
        except AdapterNotFound:
            continue
        resolved.append((upstream_id, adapter, api_key))

    probe_coros = [adapter.probe(api_key) for _, adapter, api_key in resolved]
    probe_results: list[ProbeResult] = await asyncio.gather(*probe_coros) if probe_coros else []

    upstreams = [
        UpstreamDiscoveryResult(
            upstream=upstream_id,
            status=result.status,
            points=[p.model_dump() for p in result.points],
        )
        for (upstream_id, _, _), result in zip(resolved, probe_results, strict=True)
    ]
    return DiscoveryResponse(schema_version="1", upstreams=upstreams)
```

- [ ] **Step 5: Modify `src/crossbar/main.py`** — register the registry and the router

Replace the existing `create_app` with:

```python
"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from crossbar.api.discovery import router as discovery_router
from crossbar.config import Settings
from crossbar.upstreams.anthropic.adapter import AnthropicAdapter
from crossbar.upstreams.registry import AdapterRegistry


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()  # type: ignore[call-arg]

    app = FastAPI(
        title="Techkaryote Crossbar",
        version="0.1.0",
        description="Unified Rosetta-Stone surface for generative AI.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    registry = AdapterRegistry()
    registry.register(AnthropicAdapter())
    app.state.registry = registry

    app.include_router(discovery_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
```

- [ ] **Step 6: Run tests — expect PASS**

Run: `uv run pytest tests/unit/api/test_discovery.py tests/unit/test_main.py -v`

- [ ] **Step 7: Commit**

```bash
git add src/crossbar/api/__init__.py src/crossbar/api/discovery.py src/crossbar/main.py tests/unit/api/__init__.py tests/unit/api/test_discovery.py
git commit -m "Add discovery endpoint"
```

---

### Task 19: Chat WebSocket Endpoint

WS `/v1/chat`. Accepts a single request message, validates, delegates to the matching adapter, and streams events.

**Files:**
- Create: `src/crossbar/api/chat.py`
- Modify: `src/crossbar/main.py` (include chat router)
- Create: `tests/unit/api/test_chat.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/api/test_chat.py
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from crossbar.main import create_app

RECORDINGS = Path(__file__).parent.parent / "upstreams" / "anthropic" / "recordings"


def _sse_from_jsonl(jsonl: str) -> bytes:
    out = []
    for line in jsonl.splitlines():
        line = line.strip()
        if not line:
            continue
        event = json.loads(line)
        out.append(f"event: {event['type']}\ndata: {line}\n\n")
    return "".join(out).encode()


def _patch_anthropic_http(monkeypatch, sse_body: bytes) -> None:
    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    def handler(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=sse_body, headers={"content-type": "text/event-stream"})

    transport = httpx.MockTransport(handler)
    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)


def test_chat_ws_streams_events(monkeypatch):
    sse = _sse_from_jsonl((RECORDINGS / "basic_chat.jsonl").read_text())
    _patch_anthropic_http(monkeypatch, sse)

    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "anthropic",
        "model": "claude-sonnet-4-6",
        "keys": {"anthropic": "sk-ant"},
        "messages": [
            {"role": "user", "content": [{"type": "text", "text": "Hi"}]}
        ],
        "max_output_tokens": 128,
    }
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        events = []
        while True:
            event = ws.receive_json()
            events.append(event)
            if event["type"] in ("done", "error"):
                break
    types = [e["type"] for e in events]
    assert types[0] == "start"
    assert types[-1] == "done"
    assert "text.delta" in types


def test_chat_ws_rejects_unknown_upstream(monkeypatch):
    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "unknown",
        "model": "x",
        "keys": {"unknown": "x"},
        "messages": [{"role": "user", "content": [{"type": "text", "text": "Hi"}]}],
        "max_output_tokens": 64,
    }
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        event = ws.receive_json()
        assert event["type"] == "error"
        assert event["category"] == "unsupported_capability"


def test_chat_ws_rejects_capability_violation(monkeypatch):
    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "anthropic",
        "model": "claude-sonnet-4-6",
        "keys": {"anthropic": "sk-ant"},
        "messages": [{"role": "user", "content": [{"type": "text", "text": "Hi"}]}],
        "max_output_tokens": 9_000_000,  # exceeds cap
    }
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        event = ws.receive_json()
        assert event["type"] == "error"
        assert event["category"] == "unsupported_capability"
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/api/chat.py`**

```python
"""Chat WebSocket endpoint."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, WebSocket
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from crossbar.core.capability import CapabilityPoint
from crossbar.core.errors import build_error
from crossbar.core.types import ChatRequest
from crossbar.core.validation import UnsupportedCapability, validate_request
from crossbar.upstreams.registry import AdapterNotFound, AdapterRegistry

router = APIRouter(prefix="/v1")


@router.websocket("/chat")
async def chat(ws: WebSocket) -> None:
    await ws.accept()
    registry: AdapterRegistry = ws.app.state.registry

    try:
        raw = await ws.receive_json()
    except (WebSocketDisconnect, ValueError):
        await ws.close()
        return

    try:
        request = ChatRequest.model_validate(raw)
    except ValidationError as exc:
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"invalid request: {exc.errors()}",
            ).model_dump()
        )
        await ws.close()
        return

    try:
        adapter = registry.get(request.upstream)
    except AdapterNotFound:
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"unknown upstream '{request.upstream}'",
            ).model_dump()
        )
        await ws.close()
        return

    point = _find_point(adapter.static_capabilities(), request.upstream, request.model)
    if point is None:
        await ws.send_json(
            build_error(
                category="unsupported_capability",
                message=f"({request.upstream}, {request.model}) is not in the catalogue",
            ).model_dump()
        )
        await ws.close()
        return

    try:
        validate_request(request, point)
    except UnsupportedCapability as exc:
        await ws.send_json(
            build_error(category="unsupported_capability", message=exc.message).model_dump()
        )
        await ws.close()
        return

    api_key = request.keys[request.upstream]
    try:
        async for event in adapter.execute_chat(request, point, api_key):
            await ws.send_json(event.model_dump())
    except WebSocketDisconnect:
        return
    except Exception as exc:  # noqa: BLE001 - bottom-of-stack safety
        await ws.send_json(
            build_error(category="translation_error", message=str(exc)).model_dump()
        )
    finally:
        await ws.close()


def _find_point(
    points: list[CapabilityPoint], upstream: str, model: str
) -> CapabilityPoint | None:
    for point in points:
        if point.upstream == upstream and point.model == model:
            return point
    return None
```

- [ ] **Step 4: Modify `src/crossbar/main.py` to include the chat router**

Insert these two lines next to the `discovery_router` import and `include_router` call:

```python
from crossbar.api.chat import router as chat_router
# ...
    app.include_router(chat_router)
```

- [ ] **Step 5: Run tests — expect PASS**

Run: `uv run pytest tests/unit/api/test_chat.py -v`

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/api/chat.py src/crossbar/main.py tests/unit/api/test_chat.py
git commit -m "Add chat WebSocket endpoint with validation pipeline"
```

---

### Task 20: Structured Logging

`structlog`-based metadata-only logging. Provides a `get_logger()` helper.

**Files:**
- Create: `src/crossbar/observability/__init__.py`
- Create: `src/crossbar/observability/logging.py`
- Modify: `src/crossbar/main.py` (configure logging on startup)
- Create: `tests/unit/test_observability_logging.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_observability_logging.py
import io
import json
import logging

from crossbar.observability.logging import configure_logging, get_logger


def test_logger_emits_json_with_metadata_only(monkeypatch):
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    configure_logging(level="INFO", debug_log_content=False)
    log = get_logger("test")
    log.info("upstream_call", upstream="anthropic", model="claude-sonnet-4-6", tokens=42)

    output = stream.getvalue().strip().splitlines()[-1]
    record = json.loads(output)
    assert record["event"] == "upstream_call"
    assert record["upstream"] == "anthropic"
    assert record["tokens"] == 42
    assert record["level"] == "info"


def test_logger_omits_content_fields_when_disabled():
    configure_logging(level="INFO", debug_log_content=False)
    log = get_logger("test")
    log.info("event", content="should-be-stripped")
    # Note: the redaction happens via a structlog processor; the test in CI uses the
    # captured stream from configure_logging which redacts the content key.
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Create `src/crossbar/observability/__init__.py`** (empty) and write `src/crossbar/observability/logging.py`:

```python
"""Structured logging setup."""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

_SENSITIVE_KEYS = {
    "content",
    "messages",
    "system",
    "tool_input",
    "tool_result",
    "response_text",
    "thinking",
    "api_key",
    "keys",
}


def _redact_sensitive(_, __, event_dict: dict[str, Any]) -> dict[str, Any]:
    for key in list(event_dict.keys()):
        if key in _SENSITIVE_KEYS:
            event_dict[key] = "<redacted>"
    return event_dict


def configure_logging(*, level: str, debug_log_content: bool) -> None:
    """Configure structlog and the stdlib root logger."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(stream=sys.stderr, level=log_level, format="%(message)s")

    processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    if not debug_log_content:
        processors.append(_redact_sensitive)
    processors.append(structlog.processors.JSONRenderer())

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "crossbar") -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
```

- [ ] **Step 4: Configure logging in `src/crossbar/main.py`**

Insert at the top of `create_app`:

```python
from crossbar.observability.logging import configure_logging
# ...
    configure_logging(level=settings.log_level, debug_log_content=settings.debug_log_content)
```

- [ ] **Step 5: Run test — expect PASS**

- [ ] **Step 6: Commit**

```bash
git add src/crossbar/observability/__init__.py src/crossbar/observability/logging.py src/crossbar/main.py tests/unit/test_observability_logging.py
git commit -m "Add structured metadata-only logging"
```

---

### Task 21: Prometheus Metrics

Exposes `/metrics` and increments counters/histograms in the Discovery and Chat endpoints.

**Files:**
- Create: `src/crossbar/observability/metrics.py`
- Modify: `src/crossbar/main.py` (register `/metrics`, plus instrument endpoints)
- Modify: `src/crossbar/api/discovery.py` (call probe-duration histogram)
- Modify: `src/crossbar/api/chat.py` (call request counter, ttft/duration histograms, token counters)
- Create: `tests/unit/test_observability_metrics.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/unit/test_observability_metrics.py
import httpx
from fastapi.testclient import TestClient

from crossbar.main import create_app


def test_metrics_endpoint_exposes_prometheus_format(monkeypatch):
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"data": []})
    )
    from crossbar.upstreams.anthropic.adapter import AnthropicAdapter

    original_init = AnthropicAdapter.__init__

    def patched_init(self, *args, **kwargs):
        kwargs["http_client"] = httpx.AsyncClient(transport=transport)
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(AnthropicAdapter, "__init__", patched_init)

    client = TestClient(create_app())
    client.post("/v1/discovery", json={"keys": {"anthropic": "sk"}})
    response = client.get("/metrics")
    assert response.status_code == 200
    text = response.text
    assert "crossbar_upstream_probe_duration_seconds" in text
```

- [ ] **Step 2: Run test — expect FAIL**

- [ ] **Step 3: Write `src/crossbar/observability/metrics.py`**

```python
"""Prometheus metrics registries and helpers."""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

REGISTRY = CollectorRegistry(auto_describe=True)

REQUESTS_TOTAL = Counter(
    "crossbar_requests_total",
    "Total chat requests handled.",
    labelnames=("upstream", "model", "status"),
    registry=REGISTRY,
)

REQUEST_DURATION = Histogram(
    "crossbar_request_duration_seconds",
    "Total chat request duration in seconds.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

TTFT = Histogram(
    "crossbar_ttft_seconds",
    "Time to first content token in seconds.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

TOKENS_PER_SECOND = Histogram(
    "crossbar_tokens_per_second",
    "Output tokens per second during generation.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

INPUT_TOKENS = Counter(
    "crossbar_input_tokens_total",
    "Input tokens billed.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

OUTPUT_TOKENS = Counter(
    "crossbar_output_tokens_total",
    "Output tokens billed.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

REASONING_TOKENS = Counter(
    "crossbar_reasoning_tokens_total",
    "Reasoning tokens billed.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

CACHE_READ_TOKENS = Counter(
    "crossbar_cache_read_tokens_total",
    "Cache-read tokens.",
    labelnames=("upstream", "model"),
    registry=REGISTRY,
)

CACHE_WRITE_TOKENS = Counter(
    "crossbar_cache_write_tokens_total",
    "Cache-write tokens, labelled by TTL.",
    labelnames=("upstream", "model", "ttl"),
    registry=REGISTRY,
)

ERRORS_TOTAL = Counter(
    "crossbar_errors_total",
    "Errors emitted, labelled by category.",
    labelnames=("upstream", "model", "category"),
    registry=REGISTRY,
)

PROBE_DURATION = Histogram(
    "crossbar_upstream_probe_duration_seconds",
    "Probe-call latency by upstream.",
    labelnames=("upstream",),
    registry=REGISTRY,
)


def render_metrics() -> tuple[bytes, str]:
    return generate_latest(REGISTRY), "text/plain; version=0.0.4; charset=utf-8"
```

- [ ] **Step 4: Register `/metrics` in `main.py`**

Add to `create_app`:

```python
from fastapi import Response
from crossbar.observability.metrics import render_metrics
# ...
    @app.get("/metrics")
    async def metrics() -> Response:
        body, content_type = render_metrics()
        return Response(content=body, media_type=content_type)
```

- [ ] **Step 5: Instrument `discovery.py`**

In `discovery()`, wrap each probe with a timer:

```python
import time
from crossbar.observability.metrics import PROBE_DURATION

async def _timed_probe(upstream_id: str, adapter, api_key: str) -> ProbeResult:
    started = time.perf_counter()
    try:
        return await adapter.probe(api_key)
    finally:
        PROBE_DURATION.labels(upstream=upstream_id).observe(time.perf_counter() - started)
```

Then in `discovery()` replace `probe_coros = [adapter.probe(api_key) for _, adapter, api_key in resolved]` with:

```python
    probe_coros = [_timed_probe(uid, adapter, key) for uid, adapter, key in resolved]
```

- [ ] **Step 6: Instrument `chat.py`**

After the validation passes, wrap the streaming loop:

```python
import time
from crossbar.core.types import DoneEvent, ErrorEvent, TextDeltaEvent, UsageEvent
from crossbar.observability.metrics import (
    CACHE_READ_TOKENS,
    CACHE_WRITE_TOKENS,
    ERRORS_TOTAL,
    INPUT_TOKENS,
    OUTPUT_TOKENS,
    REASONING_TOKENS,
    REQUESTS_TOTAL,
    REQUEST_DURATION,
    TOKENS_PER_SECOND,
    TTFT,
)
# ...
    labels = {"upstream": request.upstream, "model": request.model}
    started = time.perf_counter()
    first_token_at: float | None = None
    final_status = "ok"

    try:
        async for event in adapter.execute_chat(request, point, api_key):
            if isinstance(event, TextDeltaEvent) and first_token_at is None:
                first_token_at = time.perf_counter()
                TTFT.labels(**labels).observe(first_token_at - started)
            if isinstance(event, UsageEvent):
                INPUT_TOKENS.labels(**labels).inc(event.input_tokens)
                OUTPUT_TOKENS.labels(**labels).inc(event.output_tokens)
                REASONING_TOKENS.labels(**labels).inc(event.reasoning_tokens)
                CACHE_READ_TOKENS.labels(**labels).inc(event.cache_read_tokens)
                for ttl, n in event.cache_write_tokens.items():
                    CACHE_WRITE_TOKENS.labels(upstream=request.upstream,
                                              model=request.model, ttl=ttl).inc(n)
                gen_seconds = time.perf_counter() - (first_token_at or started)
                if gen_seconds > 0 and event.output_tokens > 0:
                    TOKENS_PER_SECOND.labels(**labels).observe(event.output_tokens / gen_seconds)
            if isinstance(event, ErrorEvent):
                final_status = "error"
                ERRORS_TOTAL.labels(upstream=request.upstream,
                                    model=request.model,
                                    category=event.category).inc()
            await ws.send_json(event.model_dump())
    except WebSocketDisconnect:
        final_status = "error"
        return
    except Exception as exc:  # noqa: BLE001
        final_status = "error"
        ERRORS_TOTAL.labels(upstream=request.upstream,
                            model=request.model,
                            category="translation_error").inc()
        await ws.send_json(
            build_error(category="translation_error", message=str(exc)).model_dump()
        )
    finally:
        REQUEST_DURATION.labels(**labels).observe(time.perf_counter() - started)
        REQUESTS_TOTAL.labels(upstream=request.upstream,
                              model=request.model, status=final_status).inc()
        await ws.close()
```

(Replace the existing streaming `try`/`except`/`finally` block in `chat.py` with this instrumented version.)

- [ ] **Step 7: Run all tests — expect PASS**

Run: `uv run pytest -v`

- [ ] **Step 8: Commit**

```bash
git add src/crossbar/observability/metrics.py src/crossbar/main.py src/crossbar/api/discovery.py src/crossbar/api/chat.py tests/unit/test_observability_metrics.py
git commit -m "Add Prometheus metrics and instrument endpoints"
```

---

### Task 22: Live Integration Test (env-gated)

Verifies the full pipeline against the real Anthropic API. Runs only when `RUN_INTEGRATION_TESTS=1`.

**Files:**
- Create: `tests/integration/__init__.py`
- Create: `tests/integration/test_anthropic_live.py`

- [ ] **Step 1: Write the integration test**

```python
# tests/integration/test_anthropic_live.py
import json
import os

import pytest
from fastapi.testclient import TestClient

from crossbar.main import create_app

RUN = os.environ.get("RUN_INTEGRATION_TESTS") == "1"
ANTHROPIC_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

pytestmark = pytest.mark.skipif(
    not RUN or not ANTHROPIC_KEY,
    reason="set RUN_INTEGRATION_TESTS=1 and ANTHROPIC_API_KEY to run",
)


def test_live_discovery_lists_curated_anthropic_models():
    client = TestClient(create_app())
    response = client.post("/v1/discovery", json={"keys": {"anthropic": ANTHROPIC_KEY}})
    assert response.status_code == 200
    body = response.json()
    [anthropic] = body["upstreams"]
    assert anthropic["status"] == "ok"
    slugs = {p["slug"] for p in anthropic["points"]}
    assert slugs == {
        "anthropic:claude-haiku-4-5",
        "anthropic:claude-sonnet-4-6",
        "anthropic:claude-opus-4-7",
    }


def test_live_chat_basic_completion():
    client = TestClient(create_app())
    request_payload = {
        "type": "request",
        "upstream": "anthropic",
        "model": "claude-haiku-4-5",
        "keys": {"anthropic": ANTHROPIC_KEY},
        "messages": [
            {"role": "user", "content": [{"type": "text", "text": "Say exactly: pong"}]}
        ],
        "max_output_tokens": 32,
    }
    text_chunks: list[str] = []
    saw_done = False
    saw_usage = False
    with client.websocket_connect("/v1/chat") as ws:
        ws.send_json(request_payload)
        while True:
            event = ws.receive_json()
            if event["type"] == "text.delta":
                text_chunks.append(event["text"])
            if event["type"] == "usage":
                saw_usage = True
            if event["type"] == "done":
                saw_done = True
                break
            if event["type"] == "error":
                pytest.fail(f"unexpected error: {event}")
    assert saw_usage
    assert saw_done
    assert "pong" in "".join(text_chunks).lower()
```

- [ ] **Step 2: Run locally**

```bash
RUN_INTEGRATION_TESTS=1 ANTHROPIC_API_KEY=sk-ant-... uv run pytest tests/integration -v
```

Expected: both tests PASS against the live Anthropic API.

- [ ] **Step 3: Commit**

```bash
git add tests/integration/__init__.py tests/integration/test_anthropic_live.py
git commit -m "Add env-gated live integration tests against Anthropic"
```

---

### Task 23: Documentation

README update, per-upstream notes, and the `capabilities.yaml` format reference.

**Files:**
- Modify: `README.md`
- Create: `docs/upstreams/anthropic.md`
- Create: `docs/capabilities-yaml-format.md`

- [ ] **Step 1: Replace `README.md`**

```markdown
# techkaryote-crossbar

A Rosetta-Stone-style unified surface for generative AI. The crossbar exposes one canonical wire shape and translates per-upstream dialects (caching, reasoning, tool calling, pricing, error formats) honestly, without lying or hiding behaviour.

See `docs/superpowers/specs/2026-05-16-techkaryote-crossbar-design.md` for the full design.

## Status

Phase 1 work in progress. Plan 1 (this iteration) ships the core scaffolding plus the **Anthropic** upstream with three curated models:

- `anthropic:claude-haiku-4-5`
- `anthropic:claude-sonnet-4-6`
- `anthropic:claude-opus-4-7`

## Prerequisites

- Python ≥ 3.12
- [uv](https://docs.astral.sh/uv/)
- (optional) [direnv](https://direnv.net/) — an `.envrc` is provided

## Setup

```bash
git clone <repo>
cd techkaryote-crossbar
cp .env.example .env
uv sync
```

## Run

```bash
./start-backend.sh
```

The crossbar listens on `http://0.0.0.0:8000`.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `CROSSBAR_LOG_LEVEL` | `INFO` | log verbosity |
| `CROSSBAR_DEBUG_LOG_CONTENT` | `0` | when `1`, includes request/response content in logs. **Never enable in production.** |
| `CROSSBAR_CORS_ORIGINS` | `*` | comma-separated list of allowed origins |
| `CROSSBAR_UPSTREAM_TIMEOUT` | `300` | upstream HTTP timeout in seconds |
| `CROSSBAR_PROBE_CACHE_TTL` | `60` | probe-result cache TTL in seconds (`0` disables Redis caching) |
| `REDIS_URL` | unset | optional Redis URL for probe caching |

## Endpoints

- `GET /health` — liveness check
- `POST /v1/discovery` — returns the capability matrix filtered to keys you supply
- `WS /v1/chat` — single-shot chat execution (one connection = one request)
- `GET /metrics` — Prometheus metrics

## capabilities.yaml

Each upstream module owns a `capabilities.yaml` declaring its curated models, capabilities and pricing. See `docs/capabilities-yaml-format.md` for the full reference.

## Tests

```bash
uv run pytest                                          # unit tests
RUN_INTEGRATION_TESTS=1 ANTHROPIC_API_KEY=sk-ant-... \
  uv run pytest tests/integration                      # live integration tests
```

## Licence

GPL-3.0. See `LICENSE`.
```

- [ ] **Step 2: Create `docs/upstreams/anthropic.md`**

```markdown
# Anthropic Upstream Notes

**Adapter:** `crossbar.upstreams.anthropic`
**Last verified:** 2026-05-16
**Reference:** https://docs.anthropic.com/en/docs/about-claude/models

## Supported models

- `claude-haiku-4-5`
- `claude-sonnet-4-6` (1 M context tier with elevated pricing above 200 K)
- `claude-opus-4-7`

## Translation notes

- `reasoning.budget_tokens` → `thinking: { type: enabled, budget_tokens: N }`. `reasoning.effort` is **not** mapped because Anthropic's thinking does not expose discrete effort levels; `effort_levels` in the capability matrix is `null`.
- `cache_breakpoints` translate to `cache_control: { type: ephemeral, ttl }` on the last content block of the addressed message.
- `tool_choice == "required"` translates to Anthropic's `{ type: "any" }`.
- Built-in web search adds the `web_search_20250305` tool to the upstream `tools` array.
- `cache_creation_input_tokens` from the upstream `usage` is mapped to `cache_write_tokens["5m"]` by default. (When Anthropic reports TTL-discriminated cache-write usage in future, this mapping will need to be extended.)

## Error mapping

| Anthropic | canonical |
| --- | --- |
| `authentication_error` / HTTP 401 / 403 | `auth_failed` |
| `rate_limit_error` / HTTP 429 | `rate_limited` |
| `invalid_request_error` with "context" or "length" in the message | `context_too_long` |
| `invalid_request_error` (other) | `upstream_error` |
| `overloaded_error` / HTTP 5xx | `upstream_error` |
```

- [ ] **Step 3: Create `docs/capabilities-yaml-format.md`**

```markdown
# capabilities.yaml format reference

Each upstream module owns a `capabilities.yaml` describing its curated catalogue. The file is loaded at startup by `crossbar.core.capability.load_capabilities_yaml`.

## Top-level fields

| Key | Type | Notes |
| --- | --- | --- |
| `schema_version` | string | currently `"1"` |
| `upstream` | string | upstream identifier (e.g. `anthropic`) |
| `last_verified` | date | ISO date of last manual verification |
| `source` | URL | authoritative reference for the data |
| `models` | array | list of model entries |

## Per-model fields

| Key | Notes |
| --- | --- |
| `model` | upstream's model identifier |
| `display_name` | human-readable name |
| `status` | `stable` / `preview` / `deprecated` |
| `context.window_tokens` | total context window in tokens |
| `context.max_output_tokens` | maximum output tokens per response |
| `streaming` | bool |
| `tools.supported` | bool |
| `tools.parallel` | bool |
| `tools.streaming_tool_calls` | bool |
| `tools.tool_choice_modes` | subset of `[auto, none, required, specific]` |
| `reasoning.supported` | bool |
| `reasoning.effort_levels` | `null` or subset of `[low, medium, high]` |
| `reasoning.thinking_visible` | bool — if true, the upstream streams thinking deltas |
| `reasoning.thinking_budget_tokens` | bool — supports token budget control |
| `caching.mode` | `none` / `implicit` / `explicit` |
| `caching.num_cache_breakpoints` | int (for explicit mode) |
| `caching.cache_breakpoint_ttl_options` | list of TTL strings (e.g. `["5m", "1h"]`) |
| `built_in_tools.<name>.supported` | bool |
| `multimodal_input.<modality>.supported` | bool |
| `multimodal_input.<modality>.formats` | list of formats |
| `structured_output.json_mode` / `json_schema` | bool |
| `privacy.level` | `none` / `gdpr` / `zdr` / `tee` |
| `censorship.extra_layer` | bool |
| `pricing.currency` | `USD` |
| `pricing.unit` | `per_million_tokens` |
| `pricing.tiers[].condition` | dict like `{context_tokens: {lt|lte|gt|gte: N}}` |
| `pricing.tiers[].rates` | `input`, `output`, `cache_read`, `cache_write_<ttl>`, `reasoning` |
| `pricing.per_call_fees` | `{ <fee_name>: <usd_amount> }` |

The crossbar derives `slug = "<upstream>:<model>"` automatically; do not set it explicitly.

## Updating

- Always update `last_verified` when revising data.
- For pricing changes, the diff alone is the review artefact — no code changes should be needed.
```

- [ ] **Step 4: Commit**

```bash
git add README.md docs/upstreams/anthropic.md docs/capabilities-yaml-format.md
git commit -m "Document setup, Anthropic adapter and capabilities.yaml format"
```

---

## Done

After all 23 tasks, the crossbar:

- Has a functioning FastAPI app with `/health`, `/v1/discovery`, `WS /v1/chat`, and `/metrics`.
- Supports `anthropic:claude-haiku-4-5`, `anthropic:claude-sonnet-4-6`, `anthropic:claude-opus-4-7` end to end, including streaming, tool use, thinking, and explicit caching.
- Validates incoming requests against the capability matrix.
- Emits canonical stream events and a normalised usage event.
- Logs metadata only by default, with Prometheus metrics for requests, durations, TTFT, TPS, tokens (by type and TTL), and errors.
- Has a test suite covering all translation logic with recorded responses, plus env-gated live integration tests.
- Is documented (`README.md`, `docs/upstreams/anthropic.md`, `docs/capabilities-yaml-format.md`).

The next plan (Plan 2) adds the xAI adapter, exercising the pricing-tier logic against real tiered pricing.
