"""P1 / P2 / P4（core.multi_counter.count_multi）のテスト。"""
import pytest
import tiktoken

from core.multi_counter import count_multi
from core.token_counter import UtcError


def test_exact_entries_match_tiktoken():
    text = "Multiple models should be counted in one call."
    data = count_multi(text, ["gpt-4o", "gpt-4"])
    by_model = {r["model"]: r for r in data["result"]["results"]}
    assert by_model["gpt-4o"]["tokens"] == len(
        tiktoken.get_encoding("o200k_base").encode(text))
    assert by_model["gpt-4"]["tokens"] == len(
        tiktoken.get_encoding("cl100k_base").encode(text))
    assert all(r["method"] == "exact" for r in by_model.values())


def test_approximate_entries_are_marked():
    data = count_multi("hello world", ["claude", "gemini"])
    for entry in data["result"]["results"]:
        assert entry["method"] == "approximate"
        assert entry["encoding"] is None
        assert "note" in entry and entry["note"]


def test_default_models():
    data = count_multi("default set")
    models = [r["model"] for r in data["result"]["results"]]
    assert models == ["gpt-4o", "gpt-4", "claude", "gemini"]


def test_characters_and_bytes_reported():
    text = "これはテストです"  # 8 chars, 24 bytes in UTF-8
    data = count_multi(text, ["gpt-4o"])
    assert data["result"]["characters"] == 8
    assert data["result"]["bytes"] == 24
    # 日本語向けの注記が付く
    assert "note" in data["result"]


def test_billing_note_present_in_meta():
    data = count_multi("billing", ["gpt-4o"])
    assert "billing_note" in data["meta"]
    assert "billed" in data["meta"]["billing_note"]


def test_unsupported_model_rejected():
    with pytest.raises(UtcError) as e:
        count_multi("hello", ["gpt-4o", "unknown-model"])
    assert e.value.code == "UNSUPPORTED_MODEL"


def test_empty_text_rejected():
    with pytest.raises(UtcError) as e:
        count_multi("", ["gpt-4o"])
    assert e.value.code == "EMPTY_TEXT"


def test_cost_attached_when_requested():
    data = count_multi("cost check", ["gpt-4o"], include_cost=True)
    cost = data["result"]["results"][0]["cost"]
    assert cost["price_available"] is True
    assert cost["price_source"] and cost["price_as_of"] == "2026-12-04"
    assert cost["fx"]["pair"] == "USD/JPY" and cost["fx"]["as_of"]


def test_cost_not_attached_by_default():
    data = count_multi("no cost", ["gpt-4o"])
    assert "cost" not in data["result"]["results"][0]


def test_unpriced_model_cost_unavailable():
    # gpt-4-turbo は単価未確認のため換算対象外（仕様 §1.2）
    data = count_multi("legacy", ["gpt-4-turbo"], include_cost=True)
    cost = data["result"]["results"][0]["cost"]
    assert cost["price_available"] is False
    assert "usd" not in cost
