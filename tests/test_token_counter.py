"""既存機能（core.token_counter.count_tokens）の回帰テスト。"""
import pytest
import tiktoken

from core.token_counter import UtcError, count_tokens


def test_exact_count_matches_tiktoken():
    text = "Hello world! This is a regression test."
    data = count_tokens("gpt-4o", text)
    expected = len(tiktoken.get_encoding("o200k_base").encode(text))
    assert data["result"]["token_count"] == expected
    assert data["result"]["encoding"] == "o200k_base"
    assert data["result"]["char_count"] == len(text)


def test_cl100k_model():
    text = "これはテストです"
    data = count_tokens("gpt-4", text)
    expected = len(tiktoken.get_encoding("cl100k_base").encode(text))
    assert data["result"]["token_count"] == expected
    assert data["result"]["encoding"] == "cl100k_base"


def test_result_meta_structure():
    data = count_tokens("gpt-4o", "structure check")
    assert set(data.keys()) == {"result", "meta"}
    for key in ("model", "encoding", "char_count", "token_count", "token_per_char"):
        assert key in data["result"]
    for key in ("input_language", "input_size_bytes", "token_density",
                "model_family", "processing_time_ms", "utc_timestamp", "version"):
        assert key in data["meta"]


def test_empty_text_rejected():
    with pytest.raises(UtcError) as e:
        count_tokens("gpt-4o", "   ")
    assert e.value.code == "EMPTY_TEXT"


def test_unsupported_model_rejected():
    with pytest.raises(UtcError) as e:
        count_tokens("no-such-model", "hello")
    assert e.value.code == "UNSUPPORTED_MODEL"


def test_invalid_type_rejected():
    with pytest.raises(UtcError) as e:
        count_tokens("gpt-4o", 123)  # type: ignore[arg-type]
    assert e.value.code == "INVALID_TYPE"


def test_payload_too_large():
    with pytest.raises(UtcError) as e:
        count_tokens("gpt-4o", "a" * 100_001)
    assert e.value.code == "PAYLOAD_TOO_LARGE"
