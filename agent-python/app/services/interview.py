"""面试宝典 AI 解析服务：结合 Milvus 知识库生成详细解析版与面试背诵版答案。"""

from __future__ import annotations

import json
import re
from typing import Any

from app.core.llm import LLMGateway
from app.graph.nodes import route_domains
from app.rag.milvus_store import KnowledgeVectorStore
from app.schemas.events import InterviewGenerateRequest, InterviewGenerateResponse

VALID_CATEGORIES = {
    "java",
    "python",
    "mysql",
    "redis",
    "kafka",
    "nginx",
    "distributed",
    "general",
}
VALID_DIFFICULTIES = {"easy", "medium", "hard"}


def _infer_category(question: str, explicit: str | None) -> str:
    if explicit and explicit.strip().lower() in VALID_CATEGORIES:
        return explicit.strip().lower()
    lower = question.lower()
    if any(k in lower for k in ("redis", "缓存雪崩", "缓存穿透", "缓存击穿", "大key", "热key", "持久化", "aof", "rdb")):
        return "redis"
    if any(k in lower for k in ("mysql", "innodb", "索引", "mvcc", "sql", "慢查询", "b+树", "事务隔离", "binlog")):
        return "mysql"
    if any(k in lower for k in ("kafka", "rabbitmq", "rocketmq", "消息队列", "mq", "积压", "重平衡")):
        return "kafka"
    if any(k in lower for k in ("nginx", "反向代理", "负载均衡", "502", "504")):
        return "nginx"
    if any(k in lower for k in ("分布式", "cap", "raft", "seata", "分布式锁", "幂等", "限流", "熔断", "微服务")):
        return "distributed"
    if any(k in lower for k in ("python", "fastapi", "gil", "asyncio", "协程", "celery", "装饰器", "uvicorn")):
        return "python"
    if any(k in lower for k in ("java", "jvm", "spring", "gc", "线程池", "hashmap", "concurrenthashmap", "synchronized", "volatile", "arthas", "mybatis")):
        return "java"
    return "general"


def _extract_json_block(text: str) -> dict[str, Any] | None:
    """从大模型输出中健壮提取 JSON 对象（兼容 ```json 包裹或纯 JSON）。"""
    stripped = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, flags=re.S)
    candidate = fence.group(1) if fence else stripped
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(candidate[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


class InterviewGuideService:
    """将单道面试题解析为「详细解析版」与「面试背诵版」双版本答案。"""

    def __init__(self, store: KnowledgeVectorStore, llm: LLMGateway) -> None:
        self.store = store
        self.llm = llm

    async def generate(self, req: InterviewGenerateRequest) -> InterviewGenerateResponse:
        question = req.question.strip()
        inferred_cat = _infer_category(question, req.category)
        inferred_diff = (
            req.difficulty.strip().lower()
            if req.difficulty and req.difficulty.strip().lower() in VALID_DIFFICULTIES
            else "medium"
        )

        # 1. 检索 Milvus 已有知识库作为参考上下文
        domains = route_domains(question)
        rag_domain = domains[0] if domains and domains[0] != "general" else None
        chunks = await self.store.search(query=question, domain=rag_domain, top_k=3)
        rag_context = "\n\n".join(
            f"[{c.title} | 相关度 {c.score}]\n{c.content}" for c in chunks
        ) or "（知识库暂无直接命中，请结合资深后端架构师经验系统作答）"

        # 2. Mock 降级模式（用于无 LLM_API_KEY 的单测与离线调试）
        if self.llm.is_mock_mode:
            return self._build_mock_response(question, inferred_cat, inferred_diff, chunks)

        # 3. 调用通义千问 / OpenAI 兼容模型生成结构化双版本答案
        system_prompt = (
            "你是一位资深全栈架构师与一线大厂技术面试官，擅长把技术面试题整理成高质量的《个人面试宝典》。\n"
            "请严格只输出一个合法的 JSON 对象（不要输出 JSON 之外的多余解释），包含以下字段：\n"
            '- "question": 官方标准面试题（字符串），请将用户输入的口语化/简短/零散问题，润色改写为规范、专业、完整的一线大厂技术面试标准问法（保留原意、突出核心考点，12~60字，不要加序号或「面试题：」前缀）；\n'
            '- "category": 技术分类，只能取 ["java","python","mysql","redis","kafka","nginx","distributed","general"] 之一；\n'
            '- "difficulty": 难度等级，只能取 ["easy","medium","hard"] 之一；\n'
            '- "tags": 3~5 个核心考点关键词字符串数组；\n'
            '- "detailedAnalysis": 详细解析版（Markdown 字符串），必须包含：\n'
            "  1. 核心概念与底层原理\n"
            "  2. 关键机制/源码或配置要点（含必要代码块或对比表格）\n"
            "  3. 生产实战常见坑与排查思路\n"
            "  4. 面试官高频连环追问（2~3 个追问及简答）\n"
            '- "reciteAnswer": 面试背诵版答案（Markdown 字符串），要求：\n'
            "  1. 采用口语化、逻辑极强的「总-分-总」结构，适合面试时 1~2 分钟脱口而出\n"
            "  2. 用加粗标出必须说出口的得分关键词\n"
            "  3. 文末附 1 句精炼的「一句话记忆口诀」"
        )

        user_prompt = (
            f"### 用户原始输入题目/关键词\n{question}\n\n"
            f"### 建议分类 / 难度参考\n分类：{inferred_cat}，难度：{inferred_diff}\n\n"
            f"### 个人知识库参考切片\n{rag_context}"
        )

        raw_parts: list[str] = []
        async for token in self.llm.stream_chat(system_prompt=system_prompt, user_prompt=user_prompt):
            raw_parts.append(token)
        raw_text = "".join(raw_parts).strip()

        parsed = _extract_json_block(raw_text)
        if not parsed:
            # 容错兜底：若模型未严格返回 JSON，仍保证两个版本可用
            return InterviewGenerateResponse(
                question=question,
                category=inferred_cat,
                difficulty=inferred_diff,
                tags=[inferred_cat, "核心原理", "面试高频"],
                detailedAnalysis=raw_text or "解析生成为空，请稍后重试。",
                reciteAnswer=f"### 面试口述版\n\n> 模型未按标准 JSON 返回，以下为精简要点：\n\n{raw_text[:800]}",
                mode="llm",
            )

        category = str(parsed.get("category") or inferred_cat).strip().lower()
        if category not in VALID_CATEGORIES:
            category = inferred_cat

        difficulty = str(parsed.get("difficulty") or inferred_diff).strip().lower()
        if difficulty not in VALID_DIFFICULTIES:
            difficulty = inferred_diff

        raw_tags = parsed.get("tags")
        tags = (
            [str(t).strip() for t in raw_tags if str(t).strip()][:6]
            if isinstance(raw_tags, list) and raw_tags
            else [category, "核心原理"]
        )

        official_question = str(parsed.get("question") or "").strip() or question
        detailed = str(parsed.get("detailedAnalysis") or "").strip() or raw_text
        recite = str(parsed.get("reciteAnswer") or "").strip() or "（未生成背诵版，请点击重新生成）"

        return InterviewGenerateResponse(
            question=official_question,
            category=category,
            difficulty=difficulty,
            tags=tags,
            detailedAnalysis=detailed,
            reciteAnswer=recite,
            mode="llm",
        )

    @staticmethod
    def _build_mock_response(
        question: str,
        category: str,
        difficulty: str,
        chunks: list[Any],
    ) -> InterviewGenerateResponse:
        ref_lines = (
            "\n".join(f"- 命中知识库：**{c.title}**（相关度 `{c.score}`）" for c in chunks)
            if chunks
            else "- 当前处于离线 Mock 模式，配置 `LLM_API_KEY` 后可生成深度解析。"
        )
        detailed = (
            f"### 1. 核心原理（Mock 示例）\n针对题目《{question}》，建议从底层数据结构、并发控制与典型瓶颈三个层面展开。\n\n"
            f"### 2. 知识库参考依据\n{ref_lines}\n\n"
            "### 3. 高频连环追问\n- 线上出现相关故障时如何只读定位？\n- 高并发场景下有哪些权衡与降级方案？"
        )
        recite = (
            f"### 面试口述版（总-分-总）\n\n"
            f"**总**：关于「{question}」，核心可以概括为 **底层机制 + 典型场景 + 线上治理** 三点。\n\n"
            "**分**：\n1. 先讲清核心原理与触发条件；\n2. 再给出最稳妥的工程解决方案与参数调优；\n3. 最后补充线上排查指标与降级兜底。\n\n"
            "**一句话口诀**：先定原理、再给方案、最后落到线上可观测。"
        )
        return InterviewGenerateResponse(
            question=question,
            category=category,
            difficulty=difficulty,
            tags=[category, "核心原理", "面试高频"],
            detailedAnalysis=detailed,
            reciteAnswer=recite,
            mode="mock",
        )
