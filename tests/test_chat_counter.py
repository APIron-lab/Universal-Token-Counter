"""P3（core.multi_counter.count_chat）のテスト。

期待値は OpenAI Cookbook の公開規則を tiktoken で独立に計算して得る。
結果は公開レシピに基づく推定値であり、method は recipe_estimate、
内容部分の数え方は content_method（exact / approximate）で示される。
"""
import pytest
import tiktoken

import core.multi_counter as multi_counter
from core.multi_counter import count_chat
from core.token_counter import MAX_CHAR_COUNT, MAX_MESSAGES, UtcError


def _cookbook_total(model_encoding: str, messages):
    enc = tiktoken.get_encoding(model_encoding)
    total = 0
    for m in messages:
        total += 3  # tokens_per_message
        total += len(enc.encode(m["role"]))
        total += len(enc.encode(m["content"]))
        if m.get("name"):
            total += len(enc.encode(m["name"])) + 1  # tokens_per_name
    total += 3  # priming
    return total


MESSAGES = [
    {"role": "system", "content": "You are a helpful assistant."},
    {"role": "user", "content": "Hello, how many tokens is this?"},
    {"role": "assistant", "content": "Let me count them for you."},
]


def test_chat_matches_cookbook_rule():
    data = count_chat("gpt-4o", MESSAGES)
    expected = _cookbook_total("o200k_base", MESSAGES)
    assert data["result"]["total"] == expected
    # 合計は公開レシピに基づく推定値。内容部分は正確に数えられている
    assert data["result"]["method"] == "recipe_estimate"
    assert data["result"]["content_method"] == "exact"
    assert data["result"]["total"] == (
        data["result"]["content_tokens"] + data["result"]["overhead_tokens"]
    )
    # オーバーヘッド = 3 * メッセージ数 + 末尾 3
    assert data["result"]["overhead_tokens"] == 3 * len(MESSAGES) + 3
    assert len(data["result"]["per_message"]) == len(MESSAGES)
    assert "OpenAI Cookbook" in data["result"]["note"]
    # 実課金の保証ではない旨が note に含まれる
    assert "not an exact billed count" in data["result"]["note"]


def test_chat_name_overhead():
    messages = [{"role": "user", "content": "hi", "name": "alice"}]
    data = count_chat("gpt-4", messages)
    assert data["result"]["total"] == _cookbook_total("cl100k_base", messages)


def test_chat_approximate_model_marked():
    data = count_chat("claude", MESSAGES)
    assert data["result"]["method"] == "recipe_estimate"
    assert data["result"]["content_method"] == "approximate"
    assert data["result"]["encoding"] is None
    assert data["result"]["estimator"] == "generic_character_heuristic"
    assert data["result"]["total"] > 0


def test_chat_empty_messages_rejected():
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", [])
    assert e.value.code == "EMPTY_TEXT"


def test_chat_unsupported_model_rejected():
    with pytest.raises(UtcError) as e:
        count_chat("nope", MESSAGES)
    assert e.value.code == "UNSUPPORTED_MODEL"


def test_chat_invalid_message_rejected():
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", [{"role": "user"}])
    assert e.value.code == "INVALID_TYPE"


# --- Codex P2-1: サイズ検証はトークン化の前、全フィールド合計で -------


def test_chat_size_covers_role_and_name_not_only_content():
    # content 単体では上限未満でも、role + content + name の合計が
    # 上限を超えれば PAYLOAD_TOO_LARGE になる（旧実装は content の
    # 連結しか測らず素通りしていた再現ケース）
    content = "a" * (MAX_CHAR_COUNT - 10)
    messages = [{"role": "user", "content": content, "name": "b" * 100}]
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", messages)
    assert e.value.code == "PAYLOAD_TOO_LARGE"


def test_chat_size_validated_before_tokenization(monkeypatch):
    # トークン化が走れば即失敗するエンコーダに差し替えても、
    # サイズ検証が先に PAYLOAD_TOO_LARGE を返すことを確認する
    class ExplodingEncoding:
        def encode(self, text):
            raise AssertionError("tokenization ran before size validation")

    monkeypatch.setattr(
        multi_counter.tiktoken, "get_encoding", lambda name: ExplodingEncoding()
    )
    content = "a" * (MAX_CHAR_COUNT - 10)
    messages = [{"role": "user", "content": content, "name": "b" * 100}]
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", messages)
    assert e.value.code == "PAYLOAD_TOO_LARGE"


def test_chat_total_size_aggregates_across_messages():
    # メッセージ数上限以下でも、全メッセージの合計サイズで判定する
    messages = [
        {"role": "user", "content": "x" * 1_100} for _ in range(MAX_MESSAGES)
    ]
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", messages)
    assert e.value.code == "PAYLOAD_TOO_LARGE"


# --- 制限: メッセージ数上限 -------------------------------------------


def test_chat_too_many_messages_rejected():
    messages = [{"role": "user", "content": "hi"}] * (MAX_MESSAGES + 1)
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", messages)
    assert e.value.code == "PAYLOAD_TOO_LARGE"


# --- Codex P2-3: 未対応フィールドは黙って捨てず拒否する ----------------


def test_chat_unknown_message_field_rejected():
    messages = [
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "call_1", "type": "function"}],
        }
    ]
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", messages)
    assert e.value.code == "INVALID_TYPE"


def test_chat_function_call_field_rejected():
    messages = [
        {"role": "assistant", "content": "ok", "function_call": {"name": "f"}}
    ]
    with pytest.raises(UtcError) as e:
        count_chat("gpt-4o", messages)
    assert e.value.code == "INVALID_TYPE"
