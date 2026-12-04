from pydantic import BaseModel

class TokenCountRequest(BaseModel):
    model: str
    text: str

class TokenCountResult(BaseModel):
    model: str
    encoding: str
    char_count: int
    token_count: int
    token_per_char: float

class TokenCountMeta(BaseModel):
    input_language: str
    input_size_bytes: int
    token_density: float
    model_family: str
    processing_time_ms: float
    utc_timestamp: str
    version: str

class TokenCountSuccessResponse(BaseModel):
    result: TokenCountResult
    meta: TokenCountMeta



# --- UTC v0.2: 差別化機能（P1〜P4） -------------------------------------

from typing import Any, List, Optional

from pydantic import ConfigDict, Field


class MultiCountRequest(BaseModel):
    text: str
    models: Optional[List[str]] = None
    cost: bool = False
    # トークン数は非負が不変条件。負数は 422 で拒否する
    # （core.pricing.estimate_cost 側でも ValueError で強制される）
    output_tokens: Optional[int] = Field(default=None, ge=0)


class ChatMessage(BaseModel):
    # 未対応フィールド（tool_calls、function_call 等）を黙って捨てず、
    # 422 で明示的に拒否する
    model_config = ConfigDict(extra="forbid")

    role: str
    content: str
    name: Optional[str] = None


class ChatCountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str
    messages: List[ChatMessage]
