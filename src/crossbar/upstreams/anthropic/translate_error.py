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
