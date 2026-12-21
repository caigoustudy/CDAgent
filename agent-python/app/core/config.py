"""基于 Pydantic Settings 的应用配置。"""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# 优先读取仓库根目录统一 .env，兼容 agent-python/.env 局部覆盖
_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"
_LOCAL_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(_ROOT_ENV), str(_LOCAL_ENV)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_host: str = "127.0.0.1"
    app_port: int = 8001
    python_engine_host: str | None = None
    python_engine_port: int | None = None
    internal_api_token: str = ""
    log_level: str = "INFO"

    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = ""
    llm_model: str = "qwen4-max"
    llm_trust_env: bool = False

    embedding_base_url: str = "https://api.openai.com/v1"
    embedding_api_key: str = ""
    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536

    milvus_uri: str = "http://127.0.0.1:19530"
    milvus_token: str = ""
    milvus_db_name: str = "default"
    milvus_collection: str = "tech_knowledge_chunks"
    milvus_fallback_in_memory: bool = True


@lru_cache
def get_settings() -> Settings:
    return Settings()
