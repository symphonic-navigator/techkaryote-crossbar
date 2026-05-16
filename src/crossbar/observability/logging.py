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
    """Configure structlog and the stdlib root logger.

    Uses the stdlib integration so that structlog output is routed through
    whatever handlers are attached to the root logger — this allows tests to
    capture output by attaching their own StreamHandler before calling this
    function.
    """
    log_level = getattr(logging, level.upper(), logging.INFO)

    # Only configure the root logger format/level; do NOT replace handlers
    # (force=False so existing test handlers survive).
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(stream=sys.stderr, level=log_level, format="%(message)s")
    else:
        root.setLevel(log_level)
        for h in root.handlers:
            h.setFormatter(logging.Formatter("%(message)s"))

    # Pre-chain processors: run before passing the rendered string to stdlib.
    pre_chain: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    if not debug_log_content:
        pre_chain.append(_redact_sensitive)

    structlog.configure(
        processors=[
            *pre_chain,
            # Render to JSON and forward via stdlib logger.
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.make_filtering_bound_logger(log_level),
        cache_logger_on_first_use=False,
    )

    # Attach a ProcessorFormatter to every existing root handler so the final
    # JSON rendering happens there.
    formatter = structlog.stdlib.ProcessorFormatter(
        processor=structlog.processors.JSONRenderer(),
    )
    for handler in root.handlers:
        handler.setFormatter(formatter)


def get_logger(name: str = "crossbar") -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)
