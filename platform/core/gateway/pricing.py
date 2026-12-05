"""What a call cost, from a table of USD per million tokens by model."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

PER_MILLION = 1_000_000

# Anthropic's published list prices per million tokens; the owner checks them.
# A model id matches the longest key it starts with. Cache reads cost a tenth of
# input and five-minute cache writes a quarter more.
PRICES: dict[str, dict[str, float]] = {
    "claude-opus-4-5": {
        "input": 5.0,
        "output": 25.0,
        "cache_read": 0.5,
        "cache_write": 6.25,
    },
    "claude-opus-4": {
        "input": 15.0,
        "output": 75.0,
        "cache_read": 1.5,
        "cache_write": 18.75,
    },
    "claude-sonnet-4": {
        "input": 3.0,
        "output": 15.0,
        "cache_read": 0.3,
        "cache_write": 3.75,
    },
    "claude-3-7-sonnet": {
        "input": 3.0,
        "output": 15.0,
        "cache_read": 0.3,
        "cache_write": 3.75,
    },
    "claude-haiku-4-5": {
        "input": 1.0,
        "output": 5.0,
        "cache_read": 0.1,
        "cache_write": 1.25,
    },
    "claude-3-5-haiku": {
        "input": 0.8,
        "output": 4.0,
        "cache_read": 0.08,
        "cache_write": 1.0,
    },
}

KINDS = ("input", "output", "cache_read", "cache_write")


def _price_of(
    model: str, table: Mapping[str, Mapping[str, float]]
) -> Mapping[str, float] | None:
    keys = [key for key in table if model.startswith(key)]
    return table[max(keys, key=len)] if keys else None


def cost_usd(
    model: str,
    tokens: Mapping[str, int],
    overrides: Mapping[str, Mapping[str, float]],
) -> float | None:
    """Return the call's cost in USD, or None when the model has no price.

    `tokens` counts each kind in `KINDS`; a kind it leaves out counts zero. An
    override entry that matches the model wins over the built-in table.
    """
    price = _price_of(model, overrides) or _price_of(model, PRICES)
    if price is None or any(kind not in price for kind in KINDS):
        return None
    return sum(tokens.get(kind, 0) * price[kind] for kind in KINDS) / PER_MILLION
