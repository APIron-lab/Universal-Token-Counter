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
