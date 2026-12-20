"""Supervisor 路由节点、三领域专家检索/工具节点与综合汇总节点。"""

from __future__ import annotations

from typing import Any

from app.graph.state import AgentState
from app.rag.milvus_store import KnowledgeVectorStore
from app.tools.config_inspector import inspect_config
from app.tools.stacktrace import analyze_stacktrace

DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "java": (
        "java",
        "jvm",
        "spring",
        "arthas",
        "hikari",
        "maven",
        "oom",
        "gc",
        "thread",
        "死锁",
        "堆栈",
        "tomcat",
        "mybatis",
    ),
    "python": (
        "python",
        "fastapi",
        "uvicorn",
        "asyncio",
        "celery",
        "pip",
        "poetry",
        "uv",
        "traceback",
        "协程",
        "事件循环",
        "pydantic",
    ),
    "middleware": (
        "mysql",
        "redis",
        "kafka",
        "rabbitmq",
        "mq",
        "elasticsearch",
        "es",
        "nginx",
        "sql",
        "explain",
        "慢查询",
        "索引",
        "缓存",
        "大key",
        "502",
        "504",
        "积压",
    ),
}

DOMAIN_LABELS = {
    "java": "Java 生态专家",
    "python": "Python 生态专家",
    "middleware": "中间件诊断专家",
    "general": "通用架构顾问",
}


def route_domains(message: str, attachment_text: str = "") -> list[str]:
    """根据提问与附件关键词识别所属领域（支持跨领域多专家协同）。"""
    combined = f"{message}\n{attachment_text}".lower()
    matched: list[str] = []
    for domain, kws in DOMAIN_KEYWORDS.items():
        if any(kw in combined for kw in kws):
            matched.append(domain)
    return matched or ["general"]


def build_nodes(store: KnowledgeVectorStore):
    """绑定向量存储并生成 LangGraph 节点函数集合。"""

    async def supervisor_node(state: AgentState) -> dict[str, Any]:
        domains = route_domains(state.get("message", ""), state.get("attachment_text", ""))
        return {"routed_domains": domains}

    async def expert_analysis_node(state: AgentState) -> dict[str, Any]:
        message = state.get("message", "")
        attachment = (state.get("attachment_text") or "").strip()
        attachment_type = state.get("attachment_type") or "none"
        kb_ids = state.get("kb_ids") or []
        domains = state.get("routed_domains") or ["general"]

        # 1. 离线诊断工具按需触发
        tool_outputs: list[dict[str, Any]] = []
        if attachment:
            if attachment_type == "stacktrace" or any(
                k in attachment for k in ("Exception", "Error", "Traceback", "\tat ")
            ):
                res = analyze_stacktrace(attachment)
                tool_outputs.append(
                    {
                        "toolName": "analyze_stacktrace",
                        "inputSummary": f"堆栈文本 ({len(attachment)} 字符)",
                        "result": res,
                    }
                )
            elif attachment_type == "config" or any(
                k in attachment.lower() for k in ("proxy_pass", "spring:", "maxmemory", "innodb_")
            ):
                res = inspect_config(attachment)
                tool_outputs.append(
                    {
                        "toolName": "inspect_config",
                        "inputSummary": f"配置文本 ({len(attachment)} 字符)",
                        "result": res,
                    }
                )

        # 2. 按路由到的领域并行/依次执行混合 RAG 检索
        query = f"{message}\n{attachment[:300]}".strip()
        all_chunks: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for domain in domains:
            hits = await store.search(
                query=query,
                domain=domain if domain != "general" else None,
                kb_ids=kb_ids or None,
                top_k=3,
            )
            for h in hits:
                if h.chunk_id in seen_ids:
                    continue
                seen_ids.add(h.chunk_id)
                all_chunks.append(
                    {
                        "chunkId": h.chunk_id,
                        "docId": h.doc_id,
                        "kbId": h.kb_id,
                        "domain": h.domain,
                        "title": h.title,
                        "score": h.score,
                        "snippet": h.content[:320],
                        "content": h.content,
                    }
                )

        return {
            "retrieved_chunks": all_chunks,
            "tool_outputs": tool_outputs,
        }

    async def synthesizer_prepare_node(state: AgentState) -> dict[str, Any]:
        domains = state.get("routed_domains") or ["general"]
        chunks = state.get("retrieved_chunks") or []
        tools = state.get("tool_outputs") or []
        message = state.get("message", "")
        attachment = (state.get("attachment_text") or "").strip()

        expert_names = "、".join(DOMAIN_LABELS.get(d, d) for d in domains)
        system_prompt = (
            "你是 CDAgent 首席全栈研发与中间件诊断顾问，当前协同专家："
            f"{expert_names}。\n"
            "请严格基于提供的知识库片段与离线工具分析结果回答，使用简体中文并按以下结构输出：\n"
            "1. **根因研判**\n"
            "2. **排查步骤与只读诊断命令**（严禁建议未确认的高危删库/停服操作）\n"
            "3. **修复方案与配置建议**\n"
            "4. **参考依据**（标注命中的知识库标题）"
        )

        rag_ctx = "\n\n".join(
            f"[知识片段 {i + 1} | {c['title']} | 相关度 {c['score']}]\n{c['content']}"
            for i, c in enumerate(chunks)
        ) or "（暂无直接命中知识库片段，请结合资深工程经验给出保守且可验证的排查路径）"

        tool_ctx = "\n\n".join(
            f"[工具 {t['toolName']}] {t['result'].get('summary', '')}\n详情: {t['result'].get('findings', [])}"
            for t in tools
        ) or "（本次未触发离线静态分析工具）"

        user_prompt = (
            f"### 用户问题\n{message}\n\n"
            + (f"### 附加日志/配置内容\n```\n{attachment[:2000]}\n```\n\n" if attachment else "")
            + f"### 离线分析工具结果\n{tool_ctx}\n\n"
            + f"### 知识库检索依据\n{rag_ctx}"
        )

        # 生成高质量 Mock 降级诊断报告（当未配置 LLM_API_KEY 时用于完整链路验证）
        lines = [
            f"### 协同专家：{expert_names}\n",
            "> 当前运行在**离线 Mock 模式**（在 `agent-python/.env` 中配置 `LLM_API_KEY` 即可切换为真实大模型深度推理）。\n",
            "#### 1. 离线诊断摘要",
        ]
        if tools:
            for t in tools:
                lines.append(f"- **{t['toolName']}**：{t['result'].get('summary')}")
                for finding in t["result"].get("findings", []):
                    lines.append(f"  - {finding}")
        else:
            lines.append(f"- 已根据问题关键词路由至：{expert_names}。")

        lines.append("\n#### 2. 命中知识库与建议排查要点")
        if chunks:
            for c in chunks[:3]:
                snippet = c["snippet"].replace("\n", " ")[:180]
                lines.append(f"- **[{c['domain']}] {c['title']}**（相关度 `{c['score']}`）：{snippet}...")
        else:
            lines.append("- 当前知识库暂无匹配切片，可在「知识库管理」中导入对应领域文档或粘贴报错堆栈/配置文件。")

        lines.append("\n#### 3. 下一步建议")
        lines.append("- 如需进一步精确定位，可在输入框下方切换附件类型并粘贴完整报错堆栈、慢 SQL `EXPLAIN` 或配置文件内容。")

        return {
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "fallback_markdown": "\n".join(lines),
        }

    return supervisor_node, expert_analysis_node, synthesizer_prepare_node
