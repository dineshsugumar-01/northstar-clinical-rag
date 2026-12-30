"""Application settings loaded from environment variables / .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Northstar Clinical RAG"
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM Provider
    llm_provider: str = "ollama"  # ollama | openai | none
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_temperature: float = 0.0
    openai_api_key: str = ""
    openai_base_url: str = ""
    openai_model: str = "gpt-4o-mini"

    # Embeddings
    embedding_provider: str = "huggingface"  # huggingface | ollama
    hf_embedding_model: str = "BAAI/bge-base-en-v1.5"
    ollama_embedding_model: str = "nomic-embed-text:latest"

    # Reranker
    enable_reranker: bool = True
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Vector Store & Retrieval
    vector_store_provider: str = "chroma"  # chroma | faiss
    chunk_size: int = 512
    chunk_overlap: int = 100
    dense_top_k: int = 15
    bm25_top_k: int = 15
    final_top_k: int = 5
    dense_weight: float = 0.6
    bm25_weight: float = 0.4
    relevance_threshold: float = 0.15

    # Paths (relative to PROJECT_ROOT)
    source_docs_dir: str = "./data/source_docs"
    uploads_dir: str = "./data/uploads"
    chroma_persist_dir: str = "./data/chroma_db"
    faiss_persist_dir: str = "./data/faiss_index"
    audit_db_path: str = "./data/audit.sqlite"
    eval_set_path: str = "./eval/golden_eval_set.json"
    eval_results_dir: str = "./eval/results"

    def resolve_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
