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
