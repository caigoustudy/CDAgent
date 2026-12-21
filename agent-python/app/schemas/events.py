"""统一前后端与跨服务接口 Schema。"""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AgentChatRequest(BaseModel):
    conversationId: int | None = None
    message: str = Field(..., min_length=1, description="用户当前提问")
    kbIds: list[int] = Field(default_factory=list, description="限定检索的知识库ID列表")
    attachmentText: str | None = Field(default=None, description="离线粘贴的日志/配置/SQL文本")
    attachmentType: Literal["stacktrace", "config", "sql", "none"] = "none"
    history: list[ChatHistoryItem] = Field(default_factory=list)


class IngestRequest(BaseModel):
    docId: int
    kbId: int
    domain: Literal["java", "python", "middleware", "general"] = "general"
    title: str
    content: str


class IngestResponse(BaseModel):
    docId: int
    chunkCount: int
    backend: str


class InterviewGenerateRequest(BaseModel):
    question: str = Field(..., min_length=2, description="面试题目")
    category: str | None = Field(default=None, description="可选技术分类，留空由 AI 自动识别")
    difficulty: str | None = Field(default=None, description="可选难度: easy / medium / hard")


class InterviewGenerateResponse(BaseModel):
    question: str
    category: str
    difficulty: str
    tags: list[str]
    detailedAnalysis: str
    reciteAnswer: str
    mode: str


def format_sse(event: str, data: dict[str, Any]) -> str:
    """按 text/event-stream 标准序列化单条 SSE 事件。"""
    payload = json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"
