"""CDAgent Python AI 编排引擎单元测试。"""

from __future__ import annotations

import json
import pytest

from app.core.config import Settings
from app.core.llm import LLMGateway
from app.graph.nodes import route_domains
from app.graph.workflow import AgentWorkflow
from app.rag.chunker import split_markdown_with_code
from app.rag.milvus_store import KnowledgeVectorStore
from app.schemas.events import AgentChatRequest, InterviewGenerateRequest
from app.services.interview import InterviewGuideService
from app.tools.config_inspector import inspect_config
from app.tools.stacktrace import analyze_stacktrace


def test_markdown_chunker_preserves_code_blocks():
    md = (
        "# JVM 排障\n\n说明文本。\n"
        "```bash\njstat -gcutil 1234 1000 5\n```\n"
        "## Arthas 命令\n\n使用 thread -b 检查死锁。\n"
    )
    chunks = split_markdown_with_code(md, max_chars=200)
    assert len(chunks) >= 2
    assert any("jstat -gcutil" in c.content for c in chunks)


def test_stacktrace_analyzer_java_hikari():
    trace = (
        "java.sql.SQLTransientConnectionException: HikariPool-1 - Connection is not available, request timed out\n"
        "\tat com.zaxxer.hikari.pool.HikariPool.createTimeoutException(HikariPool.java:696)\n"
        "\tat com.example.OrderService.createOrder(OrderService.java:42)\n"
    )
    res = analyze_stacktrace(trace)
    assert res["language"] == "java"
    assert "SQLTransientConnectionException" in res["rootCause"]["type"]
    assert any("连接池" in f for f in res["findings"])


def test_config_inspector_nginx_and_spring():
    nginx = "server {\n  location /api/stream {\n    proxy_pass http://127.0.0.1:8080;\n  }\n}\n"
    res = inspect_config(nginx)
    assert res["configType"] == "nginx"
    assert any("proxy_buffering" in f["item"] for f in res["findings"])


def test_domain_router_multi_domain():
    domains = route_domains("Spring Boot 调 Redis 超时，同时 Nginx 报 502 怎么排查？")
    assert "java" in domains
    assert "middleware" in domains


@pytest.mark.asyncio
async def test_workflow_stream_end_to_end_mock():
    settings = Settings(
        llm_api_key="",
        embedding_api_key="",
        milvus_uri="http://127.0.0.1:19599",  # 强制走内存降级，避免单测依赖外部进程
        milvus_fallback_in_memory=True,
    )
    llm = LLMGateway(settings)
    store = KnowledgeVectorStore(settings, llm)
    await store.ingest_document(
        doc_id=101,
        kb_id=1,
        domain="java",
        title="jvm_oom_and_arthas",
        content="# HikariCP\nConnection is not available 排查长事务与慢 SQL。",
    )
    workflow = AgentWorkflow(store, llm)
    req = AgentChatRequest(
        message="HikariPool Connection is not available 怎么排查？",
        attachmentType="stacktrace",
        attachmentText="java.sql.SQLTransientConnectionException: HikariPool-1 - Connection is not available",
    )

    events: list[tuple[str, dict]] = []
    async for raw in workflow.run_stream(req):
        event_name = ""
        data_obj = {}
        for line in raw.strip().splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_obj = json.loads(line.split(":", 1)[1].strip())
        events.append((event_name, data_obj))

    names = [e[0] for e in events]
    assert "node_start" in names
    assert "tool_call" in names
    assert "tool_result" in names
    assert "rag_retrieved" in names
    assert "token" in names
    assert names[-1] == "done"


@pytest.mark.asyncio
async def test_interview_guide_generate_mock():
    settings = Settings(
        llm_api_key="",
        embedding_api_key="",
        milvus_uri="http://127.0.0.1:19599",
        milvus_fallback_in_memory=True,
    )
    llm = LLMGateway(settings)
    store = KnowledgeVectorStore(settings, llm)
    svc = InterviewGuideService(store, llm)
    res = await svc.generate(
        InterviewGenerateRequest(question="Redis 缓存雪崩、穿透、击穿的区别与解决方案？")
    )
    assert res.category == "redis"
    assert res.difficulty == "medium"
    assert "核心原理" in res.detailedAnalysis
    assert "面试口述版" in res.reciteAnswer
    assert res.mode == "mock"
