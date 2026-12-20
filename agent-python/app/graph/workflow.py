"""基于 LangGraph StateGraph 的多 Agent 编排与 SSE 事件流生成器。"""

from __future__ import annotations

import time
from typing import AsyncIterator

from langgraph.graph import END, START, StateGraph

from app.core.llm import LLMGateway
from app.graph.nodes import DOMAIN_LABELS, build_nodes
from app.graph.state import AgentState
from app.rag.milvus_store import KnowledgeVectorStore
from app.schemas.events import AgentChatRequest, format_sse


class AgentWorkflow:
    """编译 LangGraph 状态图并提供标准 SSE 流式执行入口。"""

    def __init__(self, store: KnowledgeVectorStore, llm: LLMGateway) -> None:
        self.store = store
        self.llm = llm
        supervisor_node, expert_node, synth_node = build_nodes(store)

        builder = StateGraph(AgentState)
        builder.add_node("supervisor", supervisor_node)
        builder.add_node("expert_analysis", expert_node)
        builder.add_node("synthesizer_prepare", synth_node)

        builder.add_edge(START, "supervisor")
        builder.add_edge("supervisor", "expert_analysis")
        builder.add_edge("expert_analysis", "synthesizer_prepare")
        builder.add_edge("synthesizer_prepare", END)

        self.graph = builder.compile()

    async def run_stream(self, req: AgentChatRequest) -> AsyncIterator[str]:
        """运行状态图并按统一契约持续输出 SSE 事件。"""
        init_state: AgentState = {
            "message": req.message,
            "kb_ids": req.kbIds,
            "attachment_text": req.attachmentText or "",
            "attachment_type": req.attachmentType,
            "history": [h.model_dump() for h in req.history],
        }

        final_state: AgentState = dict(init_state)

        try:
            yield format_sse(
                "node_start",
                {"node": "supervisor", "label": "意图识别与多领域路由", "domain": "routing"},
            )
            t0 = time.perf_counter()

            async for event in self.graph.astream(init_state, stream_mode="updates"):
                for node_name, update in event.items():
                    final_state.update(update)
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)

                    if node_name == "supervisor":
                        domains = update.get("routed_domains", ["general"])
                        yield format_sse(
                            "node_end",
                            {
                                "node": "supervisor",
                                "durationMs": elapsed_ms,
                                "routedDomains": domains,
                            },
                        )
                        labels = " / ".join(DOMAIN_LABELS.get(d, d) for d in domains)
                        yield format_sse(
                            "node_start",
                            {
                                "node": "expert_analysis",
                                "label": f"领域专家协同诊断（{labels}）",
                                "domain": ",".join(domains),
                            },
                        )
                        t0 = time.perf_counter()

                    elif node_name == "expert_analysis":
                        for tool_item in update.get("tool_outputs", []):
                            yield format_sse(
                                "tool_call",
                                {
                                    "toolName": tool_item["toolName"],
                                    "inputSummary": tool_item["inputSummary"],
                                },
                            )
                            yield format_sse(
                                "tool_result",
                                {
                                    "toolName": tool_item["toolName"],
                                    "summary": tool_item["result"].get("summary", ""),
                                    "findings": tool_item["result"].get("findings", []),
                                },
                            )

                        chunks = update.get("retrieved_chunks", [])
                        if chunks:
                            yield format_sse(
                                "rag_retrieved",
                                {
                                    "domain": ",".join(final_state.get("routed_domains", ["general"])),
                                    "chunks": [
                                        {
                                            "docId": c["docId"],
                                            "title": c["title"],
                                            "domain": c["domain"],
                                            "score": c["score"],
                                            "snippet": c["snippet"],
                                        }
                                        for c in chunks
                                    ],
                                },
                            )

                        yield format_sse(
                            "node_end",
                            {"node": "expert_analysis", "durationMs": elapsed_ms},
                        )
                        yield format_sse(
                            "node_start",
                            {"node": "synthesizer", "label": "综合研判与方案生成", "domain": "synthesis"},
                        )
                        t0 = time.perf_counter()

            # 流式生成最终诊断回答
            async for token in self.llm.stream_chat(
                system_prompt=final_state.get("system_prompt", ""),
                user_prompt=final_state.get("user_prompt", ""),
                fallback_markdown=final_state.get("fallback_markdown", ""),
            ):
                yield format_sse("token", {"content": token})

            yield format_sse(
                "node_end",
                {"node": "synthesizer", "durationMs": int((time.perf_counter() - t0) * 1000)},
            )

            citations = [
                {
                    "docId": c["docId"],
                    "title": c["title"],
                    "domain": c["domain"],
                    "score": c["score"],
                    "snippet": c["snippet"],
                }
                for c in final_state.get("retrieved_chunks", [])
            ]
            yield format_sse(
                "done",
                {
                    "citations": citations,
                    "domains": final_state.get("routed_domains", ["general"]),
                    "mode": "mock" if self.llm.is_mock_mode else "llm",
                    "vectorBackend": self.store.backend_name,
                },
            )
        except Exception as exc:
            yield format_sse(
                "error",
                {"code": "AGENT_EXECUTION_ERROR", "message": str(exc)},
            )
