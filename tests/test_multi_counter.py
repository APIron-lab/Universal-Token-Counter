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


# --- 制限: 同時計算モデル数の上限 ---------------------------------------

from core.token_counter import MAX_MODELS


def test_too_many_models_rejected():
    with pytest.raises(UtcError) as e:
        count_multi("hi", ["gpt-4o"] * (MAX_MODELS + 1))
    assert e.value.code == "PAYLOAD_TOO_LARGE"


def test_max_models_allowed():
    data = count_multi("hi", ["gpt-4o"] * MAX_MODELS)
    assert len(data["result"]["results"]) == MAX_MODELS


# --- 項目6: 汎用ヒューリスティクスの明示 --------------------------------


def test_approximate_entry_labelled_as_generic_heuristic():
    data = count_multi("hello world", ["claude"])
    entry = data["result"]["results"][0]
    assert entry["estimator"] == "generic_character_heuristic"
    # モデル固有の推定ではないことが note で明示される
    assert "NOT a model-specific estimate" in entry["note"]
    assert "Generic" in entry["note"]


# --- 項目4: GPT-4 Turbo の符号化は公式 tiktoken 定義（cl100k_base） -----


def test_gpt4_turbo_uses_cl100k_base():
    text = "GPT-4 Turbo token counting must follow the official definition."
    data = count_multi(text, ["gpt-4-turbo"])
    entry = data["result"]["results"][0]
    assert entry["encoding"] == "cl100k_base"
    assert entry["method"] == "exact"
    assert entry["tokens"] == len(
        tiktoken.get_encoding("cl100k_base").encode(text))
