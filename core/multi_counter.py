"""UTC 差別化機能 P1 / P3 / P4 のコア実装。

- P1: 複数モデルの同時計算。正確値（tiktoken で得られる符号化）と
  近似値（公開トークナイザーがないモデル向け）を分離し、近似には
  method="approximate" と note を必ず付ける。
- P3: チャット形式（messages 配列）のオーバーヘッド計算。
- P4: 文字数・バイト数・トークン数の併記。

重要: 本モジュールが返すトークン数は、公開トークナイザー（tiktoken）
または文字種別ヒューリスティクスによる推定である。実際の API 課金
トークン数はプロバイダ側のトークナイザーと配信スタックで数えられ、
一致しないことがある（BILLING_NOTE）。
"""
from __future__ import annotations

import math
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence

import tiktoken

from .pricing import estimate_cost
from .token_counter import (
    MAX_BYTES,
    MAX_CHAR_COUNT,
    SUPPORTED_MODELS,
    UtcError,
    UtcErrorCode,
    _detect_language,
)

# ---------------------------------------------------------------------------
# 課金との区別（応答に必ず含める注記）
# ---------------------------------------------------------------------------

BILLING_NOTE = (
    "Token counts are computed with the public tokenizer (tiktoken) or a "
    "character-based heuristic. Actual billed tokens are counted by each "
    "provider's own tokenizer and serving stack (including any hidden "
    "system formatting) and may differ. Treat these values as estimates "
    "for planning, not as billing figures."
)

# ---------------------------------------------------------------------------
# 近似対象モデル（公開トークナイザーがないモデル系列）
# ---------------------------------------------------------------------------

APPROXIMATE_MODELS: Dict[str, str] = {
    "claude": "Anthropic Claude (tokenizer not public)",
    "gemini": "Google Gemini (tokenizer not public)",
    "llama": "Meta Llama (approximated with a generic BPE heuristic)",
    "mistral": "Mistral (approximated with a generic BPE heuristic)",
}

DEFAULT_MODELS: List[str] = ["gpt-4o", "gpt-4", "claude", "gemini"]

APPROX_NOTE = (
    "Estimated with a character-class heuristic calibrated on public BPE "
    "tokenizers; not the vendor tokenizer. Error rates by input type are "
    "recorded in docs/APPROX_ERROR.md."
)

# ---------------------------------------------------------------------------
# ヒューリスティクス推定（文字種別ごとの係数）
#
# 係数は公開 BPE トークナイザー（o200k_base / cl100k_base）の一般的傾向
# から置いた初期値。実測誤差は scripts/measure_approx_error.py で計測し、
# docs/APPROX_ERROR.md に記録する（係数の根拠は実測側に置く）。
# ---------------------------------------------------------------------------

_COEF = {
    "latin": 0.185,       # 英字ランの 1 文字あたり（散文全体で ≒5 文字 / token になる水準）
    "digit": 0.30,        # 数字ラン
    "space": 0.10,        # 空白ラン
    "punct": 0.70,        # ASCII 記号 1 文字あたり
    "cjk": 0.80,          # CJK 文字 1 文字あたり（o200k_base の日本語効率を基準）
    "other": 1.00,        # その他（絵文字・キリル文字等）
}

_TOKEN_RUN = re.compile(
    r"(?P<latin>[A-Za-z]+)"
    r"|(?P<digit>[0-9]+)"
    r"|(?P<space>\s+)"
    r"|(?P<cjk>[぀-ヿ㐀-䶿一-鿿가-힯])"
    r"|(?P<punct>[!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~])"
    r"|(?P<other>.)",
    re.DOTALL,
)


def estimate_tokens_heuristic(text: str) -> int:
    """文字種別ヒューリスティクスでトークン数を推定する（近似専用）。"""
    total = 0.0
    for m in _TOKEN_RUN.finditer(text):
        kind = m.lastgroup or "other"
        total += len(m.group()) * _COEF[kind]
    return max(1, math.ceil(total))


# ---------------------------------------------------------------------------
# 共通バリデーション
# ---------------------------------------------------------------------------

def _validate_text(text: Any) -> None:
    if not isinstance(text, str):
        raise UtcError(UtcErrorCode.INVALID_TYPE, "text must be a string")
    if text.strip() == "":
        raise UtcError(UtcErrorCode.EMPTY_TEXT, "text must not be empty")
    if len(text) > MAX_CHAR_COUNT or len(text.encode("utf-8")) > MAX_BYTES:
        raise UtcError(
            UtcErrorCode.PAYLOAD_TOO_LARGE,
            f"Size exceeded (chars={len(text)}, bytes={len(text.encode('utf-8'))})",
        )


def _count_for_model(model: str, text: str) -> Dict[str, Any]:
    """1 モデル分の結果エントリを返す（正確値／近似値の分離はここで行う）。"""
    encoding_name = SUPPORTED_MODELS.get(model)
    if encoding_name is not None:
        enc = tiktoken.get_encoding(encoding_name)
        return {
            "model": model,
            "encoding": encoding_name,
            "tokens": len(enc.encode(text)),
            "method": "exact",
        }
    if model in APPROXIMATE_MODELS:
        return {
            "model": model,
            "encoding": None,
            "tokens": estimate_tokens_heuristic(text),
            "method": "approximate",
            "note": APPROX_NOTE,
        }
    raise UtcError(UtcErrorCode.UNSUPPORTED_MODEL, f"Unsupported model: {model}")


def _meta(text: str, started_at: float, version: str) -> Dict[str, Any]:
    return {
        "input_language": _detect_language(text),
        "input_size_bytes": len(text.encode("utf-8")),
        "processing_time_ms": (time.perf_counter() - started_at) * 1000.0,
        "utc_timestamp": datetime.now(timezone.utc).isoformat(),
        "version": version,
        "billing_note": BILLING_NOTE,
    }


# ---------------------------------------------------------------------------
# P1 (+P2, P4): 複数モデルの同時計算
# ---------------------------------------------------------------------------

def count_multi(
    text: str,
    models: Optional[Sequence[str]] = None,
    *,
    include_cost: bool = False,
    output_tokens: Optional[int] = None,
    version: str = "0.2.0",
) -> Dict[str, Any]:
    """複数モデルのトークン数を 1 回で返す。result + meta 形式。

    - models 省略時は DEFAULT_MODELS
    - include_cost=True の場合、各エントリに cost を付ける
      （単価未確認のモデルは price_available=False で換算しない）
    - result には characters / bytes を併記する（P4）
    """
    started_at = time.perf_counter()
    _validate_text(text)

    model_list = list(models) if models else list(DEFAULT_MODELS)
    for m in model_list:
        if not isinstance(m, str):
            raise UtcError(UtcErrorCode.INVALID_TYPE, "models must be strings")

    results: List[Dict[str, Any]] = []
    for model in model_list:
        entry = _count_for_model(model, text)
        if include_cost:
            entry["cost"] = estimate_cost(model, entry["tokens"], output_tokens)
        results.append(entry)

    result: Dict[str, Any] = {
        "results": results,
        "characters": len(text),
        "bytes": len(text.encode("utf-8")),
    }
    if _contains_japanese(text):
        result["note"] = (
            "Japanese text tokenizes very differently across encodings "
            "(e.g. cl100k_base needs far more tokens than o200k_base), and "
            "heuristic estimates tend to have larger errors for Japanese. "
            "See docs/APPROX_ERROR.md for measured error rates."
        )
    return {"result": result, "meta": _meta(text, started_at, version)}


def _contains_japanese(text: str) -> bool:
    return any("぀" <= ch <= "ヿ" or "一" <= ch <= "鿿" for ch in text)


# ---------------------------------------------------------------------------
# P3: チャット形式（messages 配列）のオーバーヘッド計算
#
# 規則の出典: OpenAI Cookbook "How to count tokens with tiktoken"
#   - gpt-4o / gpt-4 / gpt-3.5-turbo 系: メッセージごとに 3 tokens、
#     name がある場合は +1 token、末尾に生成開始分として +3 tokens
# この規則は OpenAI の公開レシピに基づく。他ベンダーの構造オーバー
# ヘッドは公表されていないため、近似モデルでは同じ構造分を仮定し、
# method="approximate" として返す。
# ---------------------------------------------------------------------------

CHAT_RULE_NOTE = (
    "Overhead rule follows the OpenAI Cookbook (How to count tokens with "
    "tiktoken): 3 tokens per message, +1 if a name is present, plus 3 "
    "priming tokens at the end. Other vendors do not publish their chat "
    "overhead rules; for non-OpenAI models the same structural overhead "
    "is assumed and the result is marked approximate."
)

_TOKENS_PER_MESSAGE = 3
_TOKENS_PER_NAME = 1
_PRIMING_TOKENS = 3


def count_chat(
    model: str,
    messages: Sequence[Dict[str, Any]],
    *,
    version: str = "0.2.0",
) -> Dict[str, Any]:
    """messages 配列の実効トークン数（内容＋構造オーバーヘッド）を返す。"""
    started_at = time.perf_counter()

    if not isinstance(model, str):
        raise UtcError(UtcErrorCode.INVALID_TYPE, "model must be a string")
    if model not in SUPPORTED_MODELS and model not in APPROXIMATE_MODELS:
        raise UtcError(UtcErrorCode.UNSUPPORTED_MODEL, f"Unsupported model: {model}")
    if not isinstance(messages, (list, tuple)) or len(messages) == 0:
        raise UtcError(UtcErrorCode.EMPTY_TEXT, "messages must be a non-empty list")

    encoding_name = SUPPORTED_MODELS.get(model)
    enc = tiktoken.get_encoding(encoding_name) if encoding_name else None

    per_message: List[Dict[str, Any]] = []
    content_tokens = 0
    overhead_tokens = _PRIMING_TOKENS

    for msg in messages:
        if not isinstance(msg, dict) or not isinstance(msg.get("content"), str):
            raise UtcError(
                UtcErrorCode.INVALID_TYPE,
                "each message must be an object with a string 'content'",
            )
        role = msg.get("role", "")
        if not isinstance(role, str):
            raise UtcError(UtcErrorCode.INVALID_TYPE, "role must be a string")
        content = msg["content"]

        if enc is not None:
            c_tokens = len(enc.encode(role)) + len(enc.encode(content))
            if msg.get("name"):
                c_tokens += len(enc.encode(str(msg["name"])))
        else:
            c_tokens = estimate_tokens_heuristic(role + content)
            if msg.get("name"):
                c_tokens += estimate_tokens_heuristic(str(msg["name"]))

        msg_overhead = _TOKENS_PER_MESSAGE + (
            _TOKENS_PER_NAME if msg.get("name") else 0
        )
        overhead_tokens += msg_overhead
        content_tokens += c_tokens
        per_message.append(
            {"role": role, "tokens": c_tokens + msg_overhead}
        )

    total = content_tokens + overhead_tokens
    joined = "\n".join(str(m.get("content", "")) for m in messages)
    if len(joined) > MAX_CHAR_COUNT or len(joined.encode("utf-8")) > MAX_BYTES:
        raise UtcError(UtcErrorCode.PAYLOAD_TOO_LARGE, "messages payload too large")

    result: Dict[str, Any] = {
        "model": model,
        "encoding": encoding_name,
        "total": total,
        "content_tokens": content_tokens,
        "overhead_tokens": overhead_tokens,
        "per_message": per_message,
        "method": "exact" if enc is not None else "approximate",
        "note": CHAT_RULE_NOTE,
    }
    return {"result": result, "meta": _meta(joined, started_at, version)}
