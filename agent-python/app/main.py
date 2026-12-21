"""CDAgent Python AI 编排引擎 FastAPI 入口。"""

from __future__ import annotations

from contextlib import asynccontextmanager
import hmac
import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

from app.core.config import get_settings
from app.core.llm import LLMGateway
from app.graph.workflow import AgentWorkflow
from app.rag.milvus_store import KnowledgeVectorStore
from app.schemas.events import (
    AgentChatRequest,
    IngestRequest,
    IngestResponse,
    InterviewGenerateRequest,
    InterviewGenerateResponse,
)
from app.services.interview import InterviewGuideService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


class AppContainer:
    store: KnowledgeVectorStore
    llm: LLMGateway
    workflow: AgentWorkflow
    interview_service: InterviewGuideService


container = AppContainer()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    container.llm = LLMGateway(settings)
    container.store = KnowledgeVectorStore(settings, container.llm)
    container.workflow = AgentWorkflow(container.store, container.llm)
    container.interview_service = InterviewGuideService(container.store, container.llm)

    seed_dir = Path(__file__).resolve().parents[2] / "knowledge-seed"
    loaded = await container.store.load_seed_directory(seed_dir)
    logger.info(
        "CDAgent Python 引擎启动完成 | vector_backend=%s | llm_mode=%s | seed_chunks=%d",
        container.store.backend_name,
        "mock" if container.llm.is_mock_mode else "llm",
        loaded,
    )
    yield


app = FastAPI(
    title="CDAgent Python AI Engine",
    version="0.1.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def verify_internal_token(request: Request, call_next):
    """当配置了 INTERNAL_API_TOKEN 时，强制校验所有 /internal/** 内部调用。"""
    expected = get_settings().internal_api_token.strip()
    if expected and request.url.path.startswith("/internal/"):
        provided = request.headers.get("X-Internal-Token", "").strip()
        if not hmac.compare_digest(expected, provided):
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing internal API token"},
            )
    return await call_next(request)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "vectorBackend": container.store.backend_name,
        "llmMode": "mock" if container.llm.is_mock_mode else "llm",
    }


@app.post("/internal/agent/chat/stream")
async def chat_stream(req: AgentChatRequest):
    return StreamingResponse(
        container.workflow.run_stream(req),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/internal/rag/ingest", response_model=IngestResponse)
async def ingest_document(req: IngestRequest):
    chunk_count = await container.store.ingest_document(
        doc_id=req.docId,
        kb_id=req.kbId,
        domain=req.domain,
        title=req.title,
        content=req.content,
    )
    return IngestResponse(
        docId=req.docId,
        chunkCount=chunk_count,
        backend=container.store.backend_name,
    )


@app.delete("/internal/rag/document/{doc_id}")
async def delete_document(doc_id: int):
    container.store.delete_document(doc_id)
    return {"deleted": True, "docId": doc_id}


@app.post("/internal/interview/generate", response_model=InterviewGenerateResponse)
async def generate_interview_answer(req: InterviewGenerateRequest):
    return await container.interview_service.generate(req)
