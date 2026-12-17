from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

RouteType = Literal["fast_path", "llm_tool_call", "human_handoff_locked"]
ModeType = Literal["BOT", "HUMAN"]


class ChatRequest(BaseModel):
    session_id: str = "demo-session"
    message: str = Field(..., min_length=1)


class ToolCallLog(BaseModel):
    tool_name: str
    arguments: dict[str, Any]
    result: dict[str, Any]


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    route: RouteType
    mode: ModeType
    latency_ms: float
    estimated_tokens: int
    tool_calls: list[ToolCallLog] = Field(default_factory=list)


class HandoffToggleRequest(BaseModel):
    session_id: str = "demo-session"
    mode: ModeType
