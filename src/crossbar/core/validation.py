"""Capability-matrix-driven request validation."""

from __future__ import annotations

from crossbar.core.capability import CapabilityPoint
from crossbar.core.types import (
    ChatRequest,
    ImageBlock,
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
    # Validate tool_choice against declared modes for every value.
    if request.tool_choice == "auto":
        if "auto" not in point.tools.tool_choice_modes:
            raise UnsupportedCapability("tool_choice 'auto' not in tool_choice_modes")
    elif request.tool_choice == "none":
        if "none" not in point.tools.tool_choice_modes:
            raise UnsupportedCapability("tool_choice 'none' not in tool_choice_modes")
    elif request.tool_choice == "required":
        if "required" not in point.tools.tool_choice_modes:
            raise UnsupportedCapability("tool_choice 'required' not in tool_choice_modes")
    else:
        # Specific tool name
        if "specific" not in point.tools.tool_choice_modes:
            raise UnsupportedCapability("specific tool_choice not in tool_choice_modes")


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
