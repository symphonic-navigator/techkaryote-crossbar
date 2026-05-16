from importlib.resources import files

from crossbar.core.capability import load_capabilities_yaml


def _load() -> list:
    # files(...).joinpath(...) returns a PosixPath on Python 3.12+; pass it directly.
    path = files("crossbar.upstreams.anthropic").joinpath("capabilities.yaml")
    return load_capabilities_yaml(path)


def test_anthropic_capabilities_loads_all_three_models():
    points = _load()
    slugs = {point.slug for point in points}
    assert slugs == {
        "anthropic:claude-haiku-4-5",
        "anthropic:claude-sonnet-4-6",
        "anthropic:claude-opus-4-7",
    }


def test_anthropic_models_all_explicit_cache_with_breakpoints():
    points = _load()
    for point in points:
        assert point.caching.mode == "explicit"
        assert point.caching.num_cache_breakpoints == 4
        assert set(point.caching.cache_breakpoint_ttl_options) == {"5m", "1h"}


def test_anthropic_pricing_has_two_context_tiers():
    points = _load()
    for point in points:
        assert len(point.pricing.tiers) >= 2
