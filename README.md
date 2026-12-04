
# Universal Token Counter (UTC)

High-precision multilingual token counting API with OpenAI-compatible encodings and a clean Core-first architecture.

[![CI](https://github.com/APIron-lab/Universal-Token-Counter/actions/workflows/ci.yml/badge.svg)](https://github.com/APIron-lab/Universal-Token-Counter/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/APIron-lab/Universal-Token-Counter/graph/badge.svg?token=J5TxfxeKRu)](https://codecov.io/gh/APIron-lab/Universal-Token-Counter)

## 🌐 Official Hosted API (Free Plan Available)

Universal Token Counter (UTC) is also available as a hosted API on RapidAPI.

Use the hosted version here:  
https://rapidapi.com/APIronlab/api/universal-token-counter-utc


## 🇯🇵 Japanese Overview（日本語版は後半に掲載）

本 README の後半に日本語版の包括的な解説があります。

---

## 🚀 Features
- Accurate token counting (OpenAI / tiktoken encoding)
- FastAPI HTTP API endpoint (`/utc/v0/token-count`)
- Python Core API usage (`core.token_counter`)
- Unified `result + meta` response (UTC Spec v0.1)
- Structured error responses (APIron Error Spec)
- Language detection
- High test coverage (pytest + Codecov)
- Core-first architecture for easy extension
- Production-ready packaging for AWS Lambda

This repository is the open-core implementation of APIron “Universal Token Series”.
Commercial versions (RapidAPI) will include extended features.

---

## 🧱 Project Architecture (APIron Core-first Standard)

```
universal-token-counter/
├── core/                     # Core token counting logic
│   ├── token_counter.py
│   └── __init__.py
├── backend/
│   └── fastapi_app/          # HTTP API (FastAPI)
│        ├── main.py
│        ├── router.py
│        ├── handlers.py
│        └── schemas.py
├── tests/                    # pytest unit tests
├── .github/workflows/        # CI
├── requirements.txt
└── README.md
```

---

# ⚡ HTTP API (FastAPI)

## Start API locally

```
python -m backend.fastapi_app.main
```

Server starts at:

```
http://127.0.0.1:8000
```

## Endpoint

```
POST /utc/v0/token-count
```

### Request Example (curl)

```bash
curl -X POST "http://127.0.0.1:8000/utc/v0/token-count"   -H "Content-Type: application/json"   -d '{"model":"gpt-4o","text":"これはテストです"}'
```

---

# 🧩 Python Core Usage

```python
from core.token_counter import count_tokens

data = count_tokens("gpt-4o", "Hello world!")
print(data["result"])
print(data["meta"])
```

---

# 🌐 Node.js Example (fetch)

```js
const res = await fetch("http://127.0.0.1:8000/utc/v0/token-count", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ model: "gpt-4o", text: "Hello world!" })
});
console.log(await res.json());
```

---

# 📘 Supported Models

| Model          | Encoding     |
|----------------|--------------|
| gpt-4o         | o200k_base   |
| gpt-4.1        | o200k_base   |
| gpt-4.1-mini   | o200k_base   |
| gpt-4-turbo    | cl100k_base  |
| gpt-4          | cl100k_base  |
| gpt-3.5-turbo  | cl100k_base  |

All mappings are verified against the official tiktoken definitions
(`tiktoken.encoding_for_model`); see `docs/ENCODINGS.md` for the
verification record, including the gpt-4-turbo correction
(it uses cl100k_base, not o200k_base).

---

# 🧮 Success Response (UTC Spec v0.1)

```json
{
  "result": {
    "model": "gpt-4o",
    "encoding": "o200k_base",
    "char_count": 12,
    "token_count": 9,
    "token_per_char": 0.75
  },
  "meta": {
    "input_language": "en",
    "input_size_bytes": 36,
    "token_density": 0.25,
    "model_family": "openai",
    "processing_time_ms": 1.42,
    "utc_timestamp": "2025-01-01T00:00:00Z",
    "version": "0.1.0"
  }
}
```

---

# ❌ Error Response (APIron Error Spec)

```json
{
  "error": {
    "code": "EMPTY_TEXT",
    "message": "入力テキストが空です。",
    "hint": "Provide non-empty text (not only whitespace)."
  },
  "meta": {
    "version": "0.1.0",
    "utc_timestamp": "2025-01-01T00:00:00Z"
  }
}
```

### Error Codes

| Code              | Meaning                     | HTTP |
|-------------------|-----------------------------|------|
| INVALID_TYPE      | Wrong input type            | 400  |
| EMPTY_TEXT        | Text is empty or spaces     | 422  |
| UNSUPPORTED_MODEL | Model not supported         | 400  |
| PAYLOAD_TOO_LARGE | Input too large             | 413  |

---

# ☁ Roadmap (Universal Token Series)

- UTC v1 (Pro Edition)
- UTC Efficiency Mode
- Universal Token Batch (UTB)
- Model Comparison Tool
- Universal Token Series productization
- RapidAPI release (Free → Pro upgrade)

---


---

# 🆕 v0.2 Differentiation Features (P1–P4)

## P1: Multi-model counting — `POST /utc/v0/count/multi`

Counts one text for several models in a single call and returns them
side by side in the usual `result + meta` format.

```bash
curl -X POST "http://127.0.0.1:8000/utc/v0/count/multi" -H "Content-Type: application/json" -d '{"text":"これはテストです","models":["gpt-4o","gpt-4","claude"],"cost":true}'
```

- Models backed by a public tokenizer (tiktoken) return
  `"method": "exact"` with their `encoding`.
- Models whose tokenizer is **not** public (e.g. `claude`, `gemini`,
  `llama`, `mistral`) return `"method": "approximate"`, `"encoding": null`,
  `"estimator": "generic_character_heuristic"` and a `note`. The estimate
  comes from a **generic character-class heuristic shared by all such
  models — it is not a model-specific estimate of any vendor's
  tokenizer**, and it is not a vendor token count. Measured error rates
  (mean error, MAPE, and max error by input type) are recorded in
  `docs/APPROX_ERROR.md`.
- Limits: at most **10 models** per call; text limits are the same as
  the legacy endpoint (100,000 characters / 512 KB).
- The response also reports `characters` and `bytes` (UTF-8) next to the
  token counts (P4). Japanese text tokenizes very differently across
  encodings (cl100k_base needs far more tokens than o200k_base), and
  heuristic estimates tend to have larger errors for Japanese and code.

## P2: Cost estimation (`cost: true`)

With `cost: true`, each result entry gains a `cost` block with USD and
JPY estimates. Every cost block always includes `price_source`,
`price_as_of`, and the `fx` rate with its own `source` and `as_of`, so
figures can be verified. Models without a verified price are returned
with `price_available: false` and are not estimated. Output tokens are
only included when the caller passes `output_tokens`.

## P3: Chat format — `POST /utc/v0/count/chat`

Accepts an OpenAI-style `messages` array and returns the effective
token count split into `content_tokens` and `overhead_tokens`, with a
per-message breakdown. The overhead rule follows the OpenAI Cookbook
(3 tokens per message, +1 with a name, +3 priming tokens); the rule
used is always stated in the response `note`.

Chat results are **estimates based on that public recipe**, so the
response always carries `"method": "recipe_estimate"` — even when the
message contents themselves are tokenized exactly. The content
counting method is reported separately as `content_method`
(`exact` / `approximate`). A recipe-based total is not a guarantee of
the tokens any provider will actually bill. Messages may only contain
`role`, `content`, and `name`; unsupported fields such as `tool_calls`
or `function_call` are rejected with 422 rather than silently dropped.
Limits: at most **100 messages** per call, and the combined size of
all counted fields (role + content + name) must stay within 100,000
characters / 512 KB.

## ⚠️ Tokenizer counts are not billed tokens

Counts returned by this API are computed with the public tokenizer
(tiktoken) or a heuristic estimate. **Actual billed tokens are counted
by each provider's own tokenizer and serving stack** — including any
hidden system formatting — and may differ. Use UTC values as planning
estimates, not as billing figures.

# 🇯🇵 日本語版 README

## 概要
Universal Token Counter (UTC) は、OpenAI 互換エンコーディングで  
テキストのトークン数を高精度に算出する **軽量・高精度 API** です。

- Core ロジックは純粋関数として実装
- FastAPI により HTTP API として利用可能
- 結果は `result + meta` の 2 階層で返却
- APIron Error Spec に準拠
- AWS Lambda 上での運用に最適化可能

このリポジトリはオープンソース版であり、  
商用 RapidAPI 版では追加機能が提供される予定です。

## 🌐 公開API（無料プランあり）

Universal Token Counter (UTC) は RapidAPI からも利用できます。

ホスト版はこちら：  
https://rapidapi.com/APIronlab/api/universal-token-counter-utc

---

## FastAPI エンドポイント

```
POST /utc/v0/token-count
```

curl 例：

```bash
curl -X POST http://127.0.0.1:8000/utc/v0/token-count   -H "Content-Type: application/json"   -d '{"model":"gpt-4o","text":"これはテストです"}'
```

---

## エラー仕様（日本語）

| エラーコード         | 内容                     |
|----------------------|---------------------------|
| INVALID_TYPE         | 型が不正です             |
| EMPTY_TEXT           | 空文字または空白のみ     |
| UNSUPPORTED_MODEL    | 未対応のモデルです       |
| PAYLOAD_TOO_LARGE    | 入力サイズが大きすぎます |

---

## 今後の拡張

- 高速化バージョン（Pro版）
- バッチ処理 API
- モデル比較ツール
- 「Universal Token Series」シリーズ化

## v0.2 差別化機能（日本語追記）

- `POST /utc/v0/count/multi`：複数モデルを1回で横断計算します。
  公開トークナイザーのあるモデルは正確値（`method: exact`）、ない
  モデル（Claude 等）は近似値（`method: approximate`、推定である
  ことを示す `note` つき）で返します。近似は全モデル共通の汎用
  ヒューリスティクス（`estimator: generic_character_heuristic`）に
  よるもので、モデル固有の推定でもベンダーの実測値でもありま
  せん。入力種別ごとの誤差実測（平均誤差・MAPE・最大誤差）は
  `docs/APPROX_ERROR.md` に記録しています。同時計算は最大10モデル
  までです
- `cost: true` で単価表に基づく USD／JPY の推定コストを返します。
  出典と確認日、為替レートの出典と日付を必ず含みます
- `POST /utc/v0/count/chat`：messages 配列の内容と構造オーバー
  ヘッドを分けて返します（規則は OpenAI Cookbook に基づきます）。
  結果は公開レシピに基づく推定値のため、応答の `method` は常に
  `recipe_estimate` とし、内容部分の数え方を `content_method` で
  別に示します。実課金の保証ではありません。メッセージは最大
  100件までで、`tool_calls` 等の未対応フィールドは 422 で拒否
  します
- **課金トークン数との区別**：本 API の値は公開トークナイザー
  （tiktoken）またはヒューリスティクスによる推定です。実際の課金
  トークン数は各プロバイダが自社の数え方で決定するため、一致
  しないことがあります。請求額の算定ではなく、計画用途の見積もり
  として使ってください


---

Maintainer  
APIron-lab  
https://github.com/APIron-lab


