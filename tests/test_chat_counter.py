"""P3（core.multi_counter.count_chat）のテスト。

期待値は OpenAI Cookbook の公開規則を tiktoken で独立に計算して得る。
"""
import pytest
import tiktoken

from core.multi_counter import count_chat
from core.token_counter import UtcError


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
    assert data["result"]["method"] == "exact"
    assert data["result"]["total"] == (
        data["result"]["content_tokens"] + data["result"]["overhead_tokens"]
    )
    # オーバーヘッド = 3 * メッセージ数 + 末尾 3
    assert data["result"]["overhead_tokens"] == 3 * len(MESSAGES) + 3
    assert len(data["result"]["per_message"]) == len(MESSAGES)
    assert "OpenAI Cookbook" in data["result"]["note"]


def test_chat_name_overhead():
    messages = [{"role": "user", "content": "hi", "name": "alice"}]
    data = count_chat("gpt-4", messages)
    assert data["result"]["total"] == _cookbook_total("cl100k_base", messages)


def test_chat_approximate_model_marked():
    data = count_chat("claude", MESSAGES)
    assert data["result"]["method"] == "approximate"
    assert data["result"]["encoding"] is None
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
