"""UTC P2: コスト換算のための単価表と為替レート。

単価表はコード内データとして保持する。出典と確認日を必ず応答へ含める
（UTC 差別化仕様 §1.2）。単価が確認できていないモデルは換算対象に含めない。

保守: 単価表と為替レートは月次で公式ページと突合し、PRICE_AS_OF /
FX["as_of"] を更新すること。モデルの廃止日程（例: gpt-4o 系は
2027-01-14 に API 提供終了予定と公表されている）もあわせて確認する。
"""
from __future__ import annotations

from typing import Any, Dict, Optional

# 単価の出典と確認日（全モデル共通の出典ページ。行ごとに確認済みのものだけを収録）
PRICE_SOURCE = "OpenAI API pricing page (https://developers.openai.com/api/docs/pricing)"
PRICE_AS_OF = "2026-12-04"

# USD / 1M tokens: (input, output)
PRICE_TABLE: Dict[str, Dict[str, float]] = {
    "gpt-4o": {"input": 2.50, "output": 10.00},
    "gpt-4.1": {"input": 2.00, "output": 8.00},
    "gpt-4.1-mini": {"input": 0.40, "output": 1.60},
    "gpt-4": {"input": 30.00, "output": 60.00},
    "gpt-3.5-turbo": {"input": 0.50, "output": 1.50},
    # gpt-4-turbo ($10 / $30) は 2026-12-04 の確認で出典ページから
    # 直接読み取れなかったため、仕様 §1.2「未確認のモデルは含めない」に従い未収録。
    # これはコスト換算だけの話であり、トークン数の符号化（cl100k_base、
    # 公式 tiktoken 定義と照合済み）とは無関係である（docs/ENCODINGS.md）。
}

# 為替レート（コード内保持。自動取得は行わない）
FX_USD_JPY: Dict[str, Any] = {
    "pair": "USD/JPY",
    "rate": 160.74,
    "source": "Frankfurter (central bank reference rates)",
    "as_of": "2026-12-04",
}


def estimate_cost(
    model: str,
    input_tokens: int,
    output_tokens: Optional[int] = None,
) -> Dict[str, Any]:
    """トークン数から推定コストを USD / JPY で返す。

    - 単価表にないモデルは price_available=False を返し、換算しない
    - output_tokens が None の場合は入力分のみを換算し、その旨を明示する
    - 返値はあくまで推定。実際の課金トークン数はプロバイダ側の数え方で
      決まる（core.multi_counter.BILLING_NOTE を参照）
    - 不変条件: トークン数は非負。負数が渡された場合は ValueError を
      送出する（API 層ではリクエストスキーマの ge=0 でも検証される）
    """
    if input_tokens < 0:
        raise ValueError("input_tokens must be non-negative")
    if output_tokens is not None and output_tokens < 0:
        raise ValueError("output_tokens must be non-negative")

    price = PRICE_TABLE.get(model)
    if price is None:
        return {
            "model": model,
            "price_available": False,
            "note": (
                "No verified price for this model in the UTC price table; "
                "cost is not estimated. Prices are only listed after being "
                "checked against the provider's official pricing page."
            ),
            "price_source": PRICE_SOURCE,
            "price_as_of": PRICE_AS_OF,
            "fx": dict(FX_USD_JPY),
        }

    usd = input_tokens / 1_000_000 * price["input"]
    if output_tokens is not None:
        usd += output_tokens / 1_000_000 * price["output"]

    return {
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "usd": round(usd, 6),
        "jpy": round(usd * FX_USD_JPY["rate"], 4),
        "price_available": True,
        "price_source": PRICE_SOURCE,
        "price_as_of": PRICE_AS_OF,
        "fx": dict(FX_USD_JPY),
        "note": (
            "Estimated from tokenizer-based token counts and the listed "
            "prices. Actual billed tokens are counted by the provider and "
            "may differ."
            + ("" if output_tokens is not None else " Input tokens only; no output tokens were provided.")
        ),
    }
