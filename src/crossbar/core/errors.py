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
