"""HTTP API のテスト（既存エンドポイントの回帰＋新規エンドポイント）。"""
import pytest
from fastapi.testclient import TestClient

from backend.fastapi_app.main import app


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


def test_legacy_token_count(client):
    r = client.post("/utc/v0/token-count",
                    json={"model": "gpt-4o", "text": "Hello world!"})
    assert r.status_code == 200
    body = r.json()
    assert body["result"]["token_count"] == 3
    assert body["result"]["encoding"] == "o200k_base"
    assert body["meta"]["version"] == "0.1.0"


def test_legacy_error_shape(client):
    r = client.post("/utc/v0/token-count",
                    json={"model": "gpt-4o", "text": "  "})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "EMPTY_TEXT"


def test_multi_endpoint(client):
    r = client.post("/utc/v0/count/multi",
                    json={"text": "one call, many models", "cost": True})
    assert r.status_code == 200
    body = r.json()
    assert set(body.keys()) == {"result", "meta"}
    methods = {e["model"]: e["method"] for e in body["result"]["results"]}
    assert methods["gpt-4o"] == "exact"
    assert methods["claude"] == "approximate"
    assert "billing_note" in body["meta"]


def test_multi_unsupported_model_error_shape(client):
    r = client.post("/utc/v0/count/multi",
                    json={"text": "x", "models": ["nope"]})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "UNSUPPORTED_MODEL"


def test_chat_endpoint(client):
    r = client.post("/utc/v0/count/chat", json={
        "model": "gpt-4o",
        "messages": [{"role": "user", "content": "Hi there"}],
    })
    assert r.status_code == 200
    result = r.json()["result"]
    assert result["total"] == result["content_tokens"] + result["overhead_tokens"]
    assert result["overhead_tokens"] == 6  # 3 per message + 3 priming


# --- Codex P2-2: output_tokens の負数は 422 ------------------------------

def test_multi_negative_output_tokens_rejected(client):
    r = client.post("/utc/v0/count/multi", json={
        "text": "hi", "cost": True, "output_tokens": -1,
    })
    assert r.status_code == 422


# --- Codex P2-3: チャットの未対応フィールドは 422 で明示的に拒否 --------

def test_chat_tool_calls_field_rejected(client):
    r = client.post("/utc/v0/count/chat", json={
        "model": "gpt-4o",
        "messages": [{
            "role": "assistant",
            "content": "",
            "tool_calls": [{"id": "call_1", "type": "function"}],
        }],
    })
    assert r.status_code == 422


def test_chat_function_call_field_rejected(client):
    r = client.post("/utc/v0/count/chat", json={
        "model": "gpt-4o",
        "messages": [{
            "role": "assistant", "content": "ok",
            "function_call": {"name": "f"},
        }],
    })
    assert r.status_code == 422


# --- 項目5: チャット結果は公開レシピに基づく推定値として返る ------------

def test_chat_method_is_recipe_estimate(client):
    r = client.post("/utc/v0/count/chat", json={
        "model": "gpt-4o",
        "messages": [{"role": "user", "content": "Hi there"}],
    })
    assert r.status_code == 200
    result = r.json()["result"]
    assert result["method"] == "recipe_estimate"
    assert result["content_method"] == "exact"


# --- 項目8: 同時計算モデル数の上限 ---------------------------------------

def test_multi_too_many_models_rejected(client):
    r = client.post("/utc/v0/count/multi", json={
        "text": "hi", "models": ["gpt-4o"] * 11,
    })
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


# --- 項目4: 既存 API でも GPT-4 Turbo は cl100k_base で数える -------------

def test_legacy_gpt4_turbo_encoding(client):
    import tiktoken
    text = "Hello world!"
    r = client.post("/utc/v0/token-count",
                    json={"model": "gpt-4-turbo", "text": text})
    assert r.status_code == 200
    body = r.json()
    assert body["result"]["encoding"] == "cl100k_base"
    assert body["result"]["token_count"] == len(
        tiktoken.get_encoding("cl100k_base").encode(text))
