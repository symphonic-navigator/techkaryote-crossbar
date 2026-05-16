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
