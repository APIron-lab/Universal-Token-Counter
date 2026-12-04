"""モデル→符号化マッピングが公式 tiktoken の定義と一致することの回帰テスト。

2026-12-04 の照合で gpt-4-turbo のマッピング誤り（o200k_base と
していたが公式は cl100k_base）が見つかった。再発防止として、
SUPPORTED_MODELS の全エントリを tiktoken.encoding_for_model と
常時突合する。記録は docs/ENCODINGS.md。
"""
import pytest
import tiktoken

from core.token_counter import SUPPORTED_MODELS


@pytest.mark.parametrize(
    "model,encoding", sorted(SUPPORTED_MODELS.items())
)
def test_mapping_matches_official_tiktoken(model, encoding):
    assert tiktoken.encoding_for_model(model).name == encoding
