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
