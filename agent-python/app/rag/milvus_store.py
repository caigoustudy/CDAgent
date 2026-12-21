"""Milvus 2.x 向量检索封装，支持混合关键词加权与进程内开发降级。"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import math
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.llm import LLMGateway
from app.rag.chunker import split_markdown_with_code

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    chunk_id: str
    doc_id: int
    kb_id: int
    domain: str
    title: str
    content: str
    score: float


class KnowledgeVectorStore:
    """优先连接本机 Milvus 2.x；不可达且允许降级时使用进程内向量检索。"""

    def __init__(
        self,
        settings: Settings | None = None,
        llm: LLMGateway | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.llm = llm or LLMGateway(self.settings)
        self._milvus_client: Any = None
        self._backend = "memory"
        self._memory_rows: list[dict[str, Any]] = []
        self._init_milvus()

    @property
    def backend_name(self) -> str:
        return self._backend

    def _init_milvus(self) -> None:
        try:
            from pymilvus import DataType, MilvusClient

            client = MilvusClient(
                uri=self.settings.milvus_uri,
                token=self.settings.milvus_token or None,
                timeout=3.0,
            )
            db_name = (self.settings.milvus_db_name or "default").strip()
            if db_name and db_name != "default":
                existing_dbs = client.list_databases()
                if db_name not in existing_dbs:
                    client.create_database(db_name=db_name)
                    logger.info("已自动创建 Milvus 数据库: %s", db_name)
                client.use_database(db_name=db_name)

            collection = self.settings.milvus_collection
            need_create = not client.has_collection(collection)
            if not need_create:
                desc = client.describe_collection(collection)
                emb_field = next((f for f in desc.get("fields", []) if f.get("name") == "embedding"), None)
                existing_dim = emb_field.get("params", {}).get("dim") if emb_field else None
                if existing_dim is not None and int(existing_dim) != self.settings.embedding_dim:
                    stats = client.get_collection_stats(collection)
                    row_count = int(stats.get("row_count", 0))
                    if row_count == 0:
                        logger.warning(
                            "检测到空 Collection %s 维度 (%s) 与配置 (%s) 不一致，自动重建",
                            collection,
                            existing_dim,
                            self.settings.embedding_dim,
                        )
                        client.drop_collection(collection)
                        need_create = True
                    else:
                        raise ValueError(
                            f"Milvus Collection {collection} 维度为 {existing_dim}，与当前配置 {self.settings.embedding_dim} 不一致且包含 {row_count} 条数据，请手动处理。"
                        )

            if need_create:
                schema = client.create_schema(auto_id=False, enable_dynamic_field=True)
                schema.add_field("chunk_id", DataType.VARCHAR, is_primary=True, max_length=128)
                schema.add_field("kb_id", DataType.INT64)
                schema.add_field("doc_id", DataType.INT64)
                schema.add_field("domain", DataType.VARCHAR, max_length=32)
                schema.add_field("title", DataType.VARCHAR, max_length=256)
                schema.add_field("content", DataType.VARCHAR, max_length=8192)
                schema.add_field("embedding", DataType.FLOAT_VECTOR, dim=self.settings.embedding_dim)

                index_params = client.prepare_index_params()
                index_params.add_index(
                    field_name="embedding",
                    index_type="AUTOINDEX",
                    metric_type="COSINE",
                )
                client.create_collection(
                    collection_name=collection,
                    schema=schema,
                    index_params=index_params,
                )
            self._milvus_client = client
            self._backend = "milvus"
            logger.info("已连接 Milvus: %s | db=%s | collection=%s", self.settings.milvus_uri, db_name, collection)
        except Exception as exc:
            if not self.settings.milvus_fallback_in_memory:
                raise
            logger.warning("Milvus 暂不可达 (%s)，降级使用进程内检索", exc)
            self._milvus_client = None
            self._backend = "memory"

    async def ingest_document(
        self,
        doc_id: int,
        kb_id: int,
        domain: str,
        title: str,
        content: str,
    ) -> int:
        """切分文档、生成向量并写入 Milvus（先清理同 doc_id 旧切片保证幂等）。"""
        chunks = split_markdown_with_code(content)
        if not chunks:
            return 0

        vectors = await self.llm.embed_texts([c.content for c in chunks])
        rows = [
            {
                "chunk_id": f"doc_{doc_id}_c_{c.chunk_index}",
                "kb_id": kb_id,
                "doc_id": doc_id,
                "domain": domain,
                "title": f"{title} / {c.heading}",
                "content": c.content[:8000],
                "embedding": vec,
            }
            for c, vec in zip(chunks, vectors)
        ]

        self.delete_document(doc_id)

        if self._milvus_client is not None:
            self._milvus_client.insert(
                collection_name=self.settings.milvus_collection,
                data=rows,
            )
        else:
            self._memory_rows.extend(rows)

        return len(rows)

    def delete_document(self, doc_id: int) -> None:
        if self._milvus_client is not None:
            self._milvus_client.delete(
                collection_name=self.settings.milvus_collection,
                filter=f"doc_id == {int(doc_id)}",
            )
        else:
            self._memory_rows = [r for r in self._memory_rows if r["doc_id"] != doc_id]

    async def search(
        self,
        query: str,
        domain: str | None = None,
        kb_ids: list[int] | None = None,
        top_k: int = 4,
    ) -> list[RetrievedChunk]:
        """按领域与知识库 ID 过滤，执行向量 + 关键词混合打分。"""
        query_vec = (await self.llm.embed_texts([query]))[0]
        keywords = [k for k in query.lower().replace("，", " ").replace("。", " ").split() if len(k) >= 2]

        if self._milvus_client is not None:
            filters: list[str] = []
            if domain and domain != "general":
                filters.append(f'domain == "{domain}"')
            if kb_ids:
                ids_expr = ", ".join(str(int(i)) for i in kb_ids)
                filters.append(f"kb_id in [{ids_expr}]")
            filter_expr = " and ".join(filters) if filters else ""

            res = self._milvus_client.search(
                collection_name=self.settings.milvus_collection,
                data=[query_vec],
                limit=max(top_k * 2, 6),
                filter=filter_expr,
                output_fields=["chunk_id", "kb_id", "doc_id", "domain", "title", "content"],
            )
            hits = res[0] if res else []
            candidates = [
                RetrievedChunk(
                    chunk_id=h["entity"]["chunk_id"],
                    doc_id=int(h["entity"]["doc_id"]),
                    kb_id=int(h["entity"]["kb_id"]),
                    domain=str(h["entity"]["domain"]),
                    title=str(h["entity"]["title"]),
                    content=str(h["entity"]["content"]),
                    score=self._hybrid_score(float(h.get("distance", 0.0)), str(h["entity"]["content"]), keywords),
                )
                for h in hits
            ]
        else:
            candidates = []
            for row in self._memory_rows:
                if domain and domain != "general" and row["domain"] != domain:
                    continue
                if kb_ids and row["kb_id"] not in kb_ids:
                    continue
                vec_sim = self._cosine(query_vec, row["embedding"])
                score = self._hybrid_score(vec_sim, row["content"], keywords)
                candidates.append(
                    RetrievedChunk(
                        chunk_id=row["chunk_id"],
                        doc_id=int(row["doc_id"]),
                        kb_id=int(row["kb_id"]),
                        domain=row["domain"],
                        title=row["title"],
                        content=row["content"],
                        score=score,
                    )
                )

        candidates.sort(key=lambda x: x.score, reverse=True)
        return candidates[:top_k]

    async def load_seed_directory(self, seed_root: Path) -> int:
        """启动时加载 knowledge-seed 中的默认技术手册，确保开箱即可检索。"""
        if not seed_root.exists():
            return 0
        domain_kb_map = {"java": 1, "python": 2, "middleware": 3}
        total_chunks = 0
        doc_seq = 9000
        for domain, kb_id in domain_kb_map.items():
            domain_dir = seed_root / domain
            if not domain_dir.exists():
                continue
            for md_file in sorted(domain_dir.glob("*.md")):
                doc_seq += 1
                text = md_file.read_text(encoding="utf-8")
                total_chunks += await self.ingest_document(
                    doc_id=doc_seq,
                    kb_id=kb_id,
                    domain=domain,
                    title=md_file.stem,
                    content=text,
                )
        return total_chunks

    @staticmethod
    def _cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a)) or 1.0
        nb = math.sqrt(sum(y * y for y in b)) or 1.0
        return dot / (na * nb)

    @staticmethod
    def _hybrid_score(vec_score: float, content: str, keywords: list[str]) -> float:
        lower_content = content.lower()
        if not keywords:
            return round(vec_score, 4)
        hits = sum(1 for kw in keywords if kw in lower_content)
        kw_bonus = min(hits / max(len(keywords), 1), 1.0) * 0.45
        return round(vec_score * 0.55 + kw_bonus, 4)
