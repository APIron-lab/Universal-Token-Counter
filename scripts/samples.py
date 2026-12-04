"""近似誤差の実測用サンプルコーパス（入力種別ごと）。

各サンプルは自作の短文で、実在の資格情報・個人情報は含まない。
chat 種別は messages 配列を JSON 文字列化したものを「テキスト」として
扱う（ヒューリスティクス推定はプレーンテキストしか見ないため、その
前提での誤差を測る）。
"""
from __future__ import annotations

import json
from typing import Dict, List

SAMPLES: Dict[str, List[str]] = {
    "japanese_prose": [
        "トークン数の見積もりは、LLM を業務に組み込む際の費用設計で最初に必要になる作業です。"
        "日本語の文章は英語に比べてトークン効率が悪く、同じ意味の文章でもモデルによって"
        "必要トークン数が大きく変わります。そのため、利用するモデルの符号化方式を前提に"
        "実測しておくことが、後からの想定外の課金を避けるうえで重要になります。",
        "春の訪れとともに、駅前の桜並木が少しずつ色づき始めた。通勤の人々は足を止めて"
        "スマートフォンを向け、短い花の季節を記録に残そうとする。気象台によれば、今年の"
        "開花は平年より三日ほど早く、満開の時期は来週半ばになる見込みだという。",
    ],
    "english_prose": [
        "Estimating token counts is the first step in designing the cost of any "
        "system that embeds a large language model. Because each provider counts "
        "tokens with its own tokenizer, the same paragraph can produce noticeably "
        "different numbers depending on the model you plan to call, and those "
        "differences translate directly into differences in the monthly bill.",
        "The committee decided to postpone the launch until the remaining defects "
        "in the payment flow were fixed. Although the marketing team had already "
        "announced the date, engineering argued that shipping with a known billing "
        "bug would cost far more in support time than a two week delay.",
    ],
    "code": [
        "def fetch_user(session, user_id):\n"
        "    user = session.query(User).filter_by(id=user_id).first()\n"
        "    if user is None:\n"
        "        raise NotFoundError(f'user {user_id} not found')\n"
        "    return {'id': user.id, 'name': user.name, 'active': user.is_active}\n",
        "async function retry(fn, attempts = 3) {\n"
        "  let lastError;\n"
        "  for (let i = 0; i < attempts; i++) {\n"
        "    try { return await fn(); } catch (e) { lastError = e; }\n"
        "  }\n"
        "  throw lastError;\n"
        "}\n",
    ],
    "json": [
        json.dumps(
            {
                "order_id": "A-2026-1204",
                "customer": {"name": "Example Corp", "tier": "pro"},
                "items": [
                    {"sku": "UTC-PRO", "qty": 2, "unit_price": 9.99},
                    {"sku": "CSV-ULTRA", "qty": 1, "unit_price": 49.0},
                ],
                "currency": "USD",
                "paid": False,
            },
            indent=2,
        ),
        json.dumps(
            {
                "model": "gpt-4o",
                "temperature": 0.2,
                "tools": [{"type": "function", "name": "count_tokens"}],
                "metadata": {"request_id": "req_88412", "tags": ["billing", "estimate"]},
            }
        ),
    ],
    "chat": [
        json.dumps(
            [
                {"role": "system", "content": "You are a careful assistant. Answer concisely."},
                {"role": "user", "content": "How many tokens does a typical Japanese business email use?"},
                {"role": "assistant", "content": "It depends on the tokenizer, but a short email is often a few hundred tokens."},
                {"role": "user", "content": "Please show the breakdown by encoding."},
            ],
            indent=2,
        ),
        json.dumps(
            [
                {"role": "system", "content": "あなたは技術文書の校正者です。誤字脱字のみを指摘してください。"},
                {"role": "user", "content": "次の文章を確認してください。トークン数の見積りは、費用設計の最初の一歩です。"},
            ],
            ensure_ascii=False,
            indent=2,
        ),
    ],
    "mixed": [
        "この API は gpt-4o と claude の両方に対応し、レスポンスは result + meta 形式で返します。"
        "Version 0.2.0 では /count/multi エンドポイントが追加され、料金は $5 per month からです。",
        "設定ファイル config.yaml の timeout を 30 秒から 120 秒へ変更した。理由は、大きな JSON "
        "ペイロード（約 512KB）の処理で頻繁にタイムアウトしていたためで、監視ダッシュボードの "
        "p95 レイテンシも改善した。",
    ],
}
