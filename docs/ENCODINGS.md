# モデルと符号化の対応（公式 tiktoken との照合記録）

## 照合結果（2026-12-04、tiktoken 0.12.0）

`core.token_counter.SUPPORTED_MODELS` の全エントリを、公式 tiktoken の
`tiktoken.encoding_for_model(model).name` と突合した。

| モデル | UTC のマッピング | tiktoken.encoding_for_model | 一致 |
|---|---|---|---|
| gpt-4o | o200k_base | o200k_base | ✓ |
| gpt-4.1 | o200k_base | o200k_base | ✓ |
| gpt-4.1-mini | o200k_base | o200k_base | ✓ |
| gpt-4-turbo | cl100k_base | cl100k_base | ✓（修正済み） |
| gpt-4 | cl100k_base | cl100k_base | ✓ |
| gpt-3.5-turbo | cl100k_base | cl100k_base | ✓ |

## GPT-4 Turbo の修正について

- UTC v0.1 のマッピングでは gpt-4-turbo を o200k_base としていたが、
  公式 tiktoken の定義では **cl100k_base** である（gpt-4-turbo 系は
  o200k_base ではなく cl100k_base を使う）。2026-12-04 の照合で
  誤りを確認し、`SUPPORTED_MODELS` を修正した。
- 影響: 既存エンドポイント `POST /utc/v0/token-count` でも、
  gpt-4-turbo の `encoding` と `token_count` は cl100k_base 基準に
  変わる。これは仕様変更ではなく、誤った符号化で数えていた不具合の
  修正である。他のモデルには影響しない。
- 回帰防止: `tests/test_encodings.py` が全エントリを
  `tiktoken.encoding_for_model` と突合するテストを常時実行する。

## トークン数の正確値とコスト換算は別問題

- gpt-4-turbo のトークン数は、公開トークナイザー（cl100k_base）で
  正確に数えられる（`method: exact`）。
- 一方、コスト換算は単価の出典確認ができていないため対象外のまま
  である（`price_available: false`）。「数えられること」と「価格が
  確認できていること」は独立に扱う（`core/pricing.py` のコメントも
  参照）。
