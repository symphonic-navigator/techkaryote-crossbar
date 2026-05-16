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
