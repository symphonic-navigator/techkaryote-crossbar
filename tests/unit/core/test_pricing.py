import pytest

from crossbar.core.capability import PricingTier
from crossbar.core.pricing import evaluate_tier


def _tiers() -> list[PricingTier]:
    return [
        PricingTier(
            condition={"context_tokens": {"lt": 200000}},
            rates={"input": 3.0, "output": 15.0},
        ),
        PricingTier(
            condition={"context_tokens": {"gte": 200000}},
            rates={"input": 6.0, "output": 22.5},
        ),
    ]


def test_evaluate_tier_below_boundary():
    tier = evaluate_tier(_tiers(), context_tokens=100)
    assert tier.rates["input"] == 3.0


def test_evaluate_tier_at_boundary():
    tier = evaluate_tier(_tiers(), context_tokens=200000)
    assert tier.rates["input"] == 6.0


def test_evaluate_tier_above_boundary():
    tier = evaluate_tier(_tiers(), context_tokens=500000)
    assert tier.rates["input"] == 6.0


def test_evaluate_tier_no_match_raises():
    with pytest.raises(ValueError):
        evaluate_tier(
            [PricingTier(condition={"context_tokens": {"lt": 10}}, rates={})],
            context_tokens=100,
        )
