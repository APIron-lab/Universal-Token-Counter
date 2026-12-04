"""近似ヒューリスティクスの誤差を入力種別ごとに実測し、docs/APPROX_ERROR.md を生成する。

参照値（「正確値」）は tiktoken の o200k_base と cl100k_base。
Claude / Gemini 等のベンダー自身のトークン数は公開トークナイザーが
ないためオフラインでは実測できない。本計測は「公開 BPE トークナイザー
2種に対してヒューリスティクスがどれだけずれるか」を測るものであり、
ベンダー実測値との誤差そのものではない。その前提を出力にも明記する。

使い方: .venv/bin/python scripts/measure_approx_error.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import tiktoken  # noqa: E402

from core.multi_counter import estimate_tokens_heuristic  # noqa: E402
from samples import SAMPLES  # noqa: E402


def _err(est: int, exact: int) -> float:
    return (est - exact) / exact * 100.0


def main() -> None:
    enc_o = tiktoken.get_encoding("o200k_base")
    enc_c = tiktoken.get_encoding("cl100k_base")

    lines = [
        "# 近似トークン推定の誤差実測（2026-12-04）",
        "",
        "対象: `core.multi_counter.estimate_tokens_heuristic`（文字種別ヒューリスティクス）。",
        "Claude / Gemini 向けの近似値がこの推定で計算される。",
        "",
        "## 前提と限界",
        "",
        "- 参照値は tiktoken の o200k_base / cl100k_base の正確値。ベンダー自身",
        "  （Anthropic / Google）のトークン数は公開トークナイザーがなく実測できないため、",
        "  本表は「公開 BPE 2種に対するずれ」であってベンダー実測との誤差ではない。",
        "- 誤差率 = (推定値 − 正確値) / 正確値 × 100。正は過大推定、負は過小推定。",
        "- サンプルは scripts/samples.py の自作短文（種別ごとに2件）。",
        "",
        "## 種別ごとの集計（平均誤差率）",
        "",
        "| 入力種別 | 件数 | vs o200k_base | vs cl100k_base |",
        "|---|---:|---:|---:|",
    ]

    detail = ["", "## サンプル明細", "",
              "| 種別 | 文字数 | o200k | cl100k | 推定 | 誤差 vs o200k | 誤差 vs cl100k |",
              "|---|---:|---:|---:|---:|---:|---:|"]

    for kind, texts in SAMPLES.items():
        errs_o, errs_c = [], []
        for text in texts:
            o = len(enc_o.encode(text))
            c = len(enc_c.encode(text))
            est = estimate_tokens_heuristic(text)
            errs_o.append(_err(est, o))
            errs_c.append(_err(est, c))
            detail.append(
                f"| {kind} | {len(text)} | {o} | {c} | {est} | "
                f"{_err(est, o):+.1f}% | {_err(est, c):+.1f}% |"
            )
        lines.append(
            f"| {kind} | {len(texts)} | {sum(errs_o)/len(errs_o):+.1f}% | "
            f"{sum(errs_c)/len(errs_c):+.1f}% |"
        )

    lines += detail
    lines += [
        "",
        "## 読み取り",
        "",
        "- 推定は o200k_base を主な基準として係数を置いているため、o200k に対する",
        "  誤差が cl100k に対する誤差より小さいのが通常である。",
        "- cl100k_base は日本語の効率が低いため、日本語系サンプルでは cl100k 参照の",
        "  誤差が大きくなる。これは推定の欠陥というより符号化間の差である。",
        "- 近似値は計画用途（費用感の把握）には使えるが、課金そのものの予測には",
        "  使えない。応答では method=approximate と note で常時その旨を示す。",
        "",
    ]

    out = Path(__file__).resolve().parent.parent / "docs" / "APPROX_ERROR.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out}")
    print("\n".join(lines[15:24]))


if __name__ == "__main__":
    main()
