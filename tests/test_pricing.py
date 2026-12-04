"""P2（core.pricing.estimate_cost）の検算テスト。"""
from core.pricing import FX_USD_JPY, estimate_cost


def test_hand_computed_gpt4o():
    # 1,000,000 input tokens * $2.50 / 1M = $2.50
    cost = estimate_cost("gpt-4o", 1_000_000)
    assert cost["usd"] == 2.50
    assert cost["jpy"] == round(2.50 * FX_USD_JPY["rate"], 4)
    assert cost["output_tokens"] is None


def test_output_tokens_only_when_provided():
    # 1M in ($2.50) + 1M out ($10.00) = $12.50
    cost = estimate_cost("gpt-4o", 1_000_000, 1_000_000)
    assert cost["usd"] == 12.50


def test_required_source_fields():
    cost = estimate_cost("gpt-4.1-mini", 500_000)
    assert cost["price_source"].startswith("OpenAI API pricing page")
    assert cost["price_as_of"] == "2026-12-04"
    assert cost["fx"]["source"] and cost["fx"]["as_of"] == "2026-12-04"
    assert cost["usd"] == 0.20  # 500k * $0.40 / 1M


def test_unpriced_model_not_estimated():
    cost = estimate_cost("gpt-4-turbo", 1000)
    assert cost["price_available"] is False
    assert "usd" not in cost


def test_approximate_model_not_priced():
    cost = estimate_cost("claude", 1000)
    assert cost["price_available"] is False
