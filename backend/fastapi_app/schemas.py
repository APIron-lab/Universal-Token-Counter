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


class MultiCountRequest(BaseModel):
    text: str
    models: Optional[List[str]] = None
    cost: bool = False
    output_tokens: Optional[int] = None


class ChatMessage(BaseModel):
    role: str
    content: str
    name: Optional[str] = None


class ChatCountRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
