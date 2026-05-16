from pathlib import Path

import pytest

from crossbar.core.capability import BuiltInToolCaps, load_capabilities_yaml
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
    validate_request(_base_request(), _point())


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
    request = _base_request(reasoning=ReasoningSpec(effort="high"))
    with pytest.raises(UnsupportedCapability):
        validate_request(request, _point())


def test_validate_accepts_reasoning_budget_when_supported():
    request = _base_request(reasoning=ReasoningSpec(budget_tokens=4096))
    validate_request(request, _point())


def test_validate_rejects_built_in_tool_unsupported():
    # web_search exists in BuiltInTools; mark the point as not supporting it so the
    # validator rejects the request.  (BuiltInTools has no code_interpreter field.)
    point = _point()
    point.built_in_tools.web_search = BuiltInToolCaps(supported=False)
    request = _base_request(
        built_in_tools=BuiltInTools(
            web_search=BuiltInToolConfig(enabled=True),
        )
    )
    with pytest.raises(UnsupportedCapability):
        validate_request(request, point)


def test_validate_silently_ignores_cache_breakpoints_when_implicit():
    point = _point()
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
