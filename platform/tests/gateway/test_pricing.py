import pytest

from core.gateway.pricing import PRICES, cost_usd

TOKENS = {
    "input": 1_000_000,
    "output": 1_000_000,
    "cache_read": 1_000_000,
    "cache_write": 1_000_000,
}


def test_each_kind_of_token_is_priced_separately():
    price = PRICES["claude-sonnet-4"]
    expected = sum(price.values())
    assert cost_usd("claude-sonnet-4-5-20250929", TOKENS, {}) == pytest.approx(expected)
    assert cost_usd("claude-sonnet-4-5", {"output": 2_000_000}, {}) == pytest.approx(
        30.0
    )


def test_the_longest_matching_key_wins():
    assert cost_usd("claude-opus-4-5-x", {"input": 1_000_000}, {}) == pytest.approx(5.0)
    assert cost_usd("claude-opus-4-1-x", {"input": 1_000_000}, {}) == pytest.approx(
        15.0
    )


def test_an_override_wins():
    prices = {
        "claude-sonnet-4": {"input": 1, "output": 1, "cache_read": 1, "cache_write": 1}
    }
    assert cost_usd("claude-sonnet-4-5", {"input": 3_000_000}, prices) == pytest.approx(
        3.0
    )


def test_an_override_can_price_an_unknown_model():
    prices = {"mine": {"input": 2, "output": 2, "cache_read": 2, "cache_write": 2}}
    assert cost_usd("mine-1", {"input": 1_000_000}, prices) == pytest.approx(2.0)


def test_an_unknown_model_has_no_cost_not_zero():
    assert cost_usd("gpt-whatever", TOKENS, {}) is None
