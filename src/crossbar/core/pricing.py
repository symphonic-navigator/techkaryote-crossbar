"""Pricing tier evaluation."""

from __future__ import annotations

from crossbar.core.capability import PricingTier


def evaluate_tier(tiers: list[PricingTier], *, context_tokens: int) -> PricingTier:
    """Return the first tier whose condition matches the given context-tokens value."""
    for tier in tiers:
        condition = tier.condition.get("context_tokens", {})
        if _matches(condition, context_tokens):
            return tier
    raise ValueError(f"No pricing tier matches context_tokens={context_tokens}")


def _matches(condition: dict[str, int], value: int) -> bool:
    for operator, threshold in condition.items():
        if operator == "lt" and not value < threshold:
            return False
        elif operator == "lte" and not value <= threshold:
            return False
        elif operator == "gt" and not value > threshold:
            return False
        elif operator == "gte" and not value >= threshold:
            return False
        elif operator not in {"lt", "lte", "gt", "gte"}:
            raise ValueError(f"Unknown pricing condition operator: {operator}")
    return True
