"""多 Agent 编排共享状态定义。"""

from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    message: str
    kb_ids: list[int]
    attachment_text: str
    attachment_type: str
    history: list[dict[str, str]]

    # 路由结果：例如 ["java", "middleware"]
    routed_domains: list[str]
    # 各领域检索命中的知识片段
    retrieved_chunks: list[dict[str, Any]]
    # 离线诊断工具调用记录与结果
    tool_outputs: list[dict[str, Any]]
    # 最终合成 Prompt 与离线 Mock 降级回答
    system_prompt: str
    user_prompt: str
    fallback_markdown: str
