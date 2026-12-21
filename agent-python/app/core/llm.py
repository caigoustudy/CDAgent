"""OpenAI 兼容模型与向量客户端，未配置 Key 时提供确定性 Mock 降级。"""

from __future__ import annotations

import asyncio
import hashlib
import math
from typing import AsyncIterator

import httpx
from openai import AsyncOpenAI

from app.core.config import Settings, get_settings


class LLMGateway:
    """统一封装 Chat Completion 与 Embedding 调用。"""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        http_client = httpx.AsyncClient(
            trust_env=self.settings.llm_trust_env,
            timeout=60.0,
        )
        self._chat_client: AsyncOpenAI | None = (
            AsyncOpenAI(
                api_key=self.settings.llm_api_key,
                base_url=self.settings.llm_base_url,
                http_client=http_client,
            )
            if self.settings.llm_api_key
            else None
        )
        self._embed_client: AsyncOpenAI | None = (
            AsyncOpenAI(
                api_key=self.settings.embedding_api_key,
                base_url=self.settings.embedding_base_url,
                http_client=http_client,
            )
            if self.settings.embedding_api_key
            else None
        )

    @property
    def is_mock_mode(self) -> bool:
        return self._chat_client is None

    async def stream_chat(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_markdown: str = "",
    ) -> AsyncIterator[str]:
        """流式生成回答；未配置 LLM_API_KEY 时输出结构化 Mock 诊断报告。"""
        if self._chat_client is None:
            text = fallback_markdown or "当前处于离线 Mock 模式（未配置 LLM_API_KEY）。"
            chunk_size = 24
            for i in range(0, len(text), chunk_size):
                yield text[i : i + chunk_size]
                await asyncio.sleep(0.01)
            return

        stream = await self._chat_client.chat.completions.create(
            model=self.settings.llm_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            stream=True,
            temperature=0.2,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """生成文本向量；未配置 EMBEDDING_API_KEY 时使用确定性哈希向量。"""
        if not texts:
            return []
        if self._embed_client is None:
            return [self._hash_embedding(t, self.settings.embedding_dim) for t in texts]

        resp = await self._embed_client.embeddings.create(
            model=self.settings.embedding_model,
            input=texts,
            dimensions=self.settings.embedding_dim,
        )
        return [item.embedding for item in resp.data]

    @staticmethod
    def _hash_embedding(text: str, dim: int) -> list[float]:
        """基于字符与词元特征的确定性单位向量，便于无 Key 联调与单测。"""
        vec = [0.0] * dim
        tokens = [tok for tok in text.lower().split() if tok]
        if not tokens:
            tokens = [text.lower()]
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]
