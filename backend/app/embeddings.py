"""Cached loaders for Hugging Face / Ollama embeddings and Cross-Encoder reranker."""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from langchain_core.embeddings import Embeddings

from app.config import Settings

logger = logging.getLogger(__name__)


class EmbeddingManager:
    """Lazy, cached embedding & reranker provider supporting Hugging Face or Ollama."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._embeddings: Embeddings | None = None
        self._active_embedding_model: str = ""
        self._reranker: Any = None
        self._reranker_failed: bool = False

    @property
    def active_embedding_model(self) -> str:
        if self._active_embedding_model:
            return self._active_embedding_model
        if self.settings.embedding_provider == "ollama":
            return f"ollama:{self.settings.ollama_embedding_model}"
        return self.settings.hf_embedding_model

    def get_embeddings(self) -> Embeddings:
        if self._embeddings is not None:
            return self._embeddings

        provider = self.settings.embedding_provider.lower()
        if provider == "ollama":
            from langchain_ollama import OllamaEmbeddings

            logger.info("Loading Ollama embeddings: %s", self.settings.ollama_embedding_model)
            self._embeddings = OllamaEmbeddings(
                model=self.settings.ollama_embedding_model,
                base_url=self.settings.ollama_base_url,
            )
            self._active_embedding_model = f"ollama:{self.settings.ollama_embedding_model}"
            return self._embeddings

        # Default: Hugging Face sentence-transformers (per assignment §5)
        try:
            from langchain_huggingface import HuggingFaceEmbeddings

            logger.info("Loading Hugging Face embeddings: %s", self.settings.hf_embedding_model)
            device = _detect_device()
            self._embeddings = HuggingFaceEmbeddings(
                model_name=self.settings.hf_embedding_model,
                model_kwargs={"device": device},
                encode_kwargs={"normalize_embeddings": True},
            )
            self._active_embedding_model = self.settings.hf_embedding_model
            return self._embeddings
        except Exception as exc:
            logger.warning(
                "Hugging Face embedding load failed (%s). Falling back to Ollama %s.",
                exc,
                self.settings.ollama_embedding_model,
            )
            from langchain_ollama import OllamaEmbeddings

            self._embeddings = OllamaEmbeddings(
                model=self.settings.ollama_embedding_model,
                base_url=self.settings.ollama_base_url,
            )
            self._active_embedding_model = f"ollama:{self.settings.ollama_embedding_model} (fallback)"
            return self._embeddings

    def get_reranker(self) -> Any | None:
        if not self.settings.enable_reranker or self._reranker_failed:
            return None
        if self._reranker is not None:
            return self._reranker
        try:
            from sentence_transformers import CrossEncoder

            logger.info("Loading cross-encoder reranker: %s", self.settings.reranker_model)
            self._reranker = CrossEncoder(self.settings.reranker_model, max_length=512)
            return self._reranker
        except Exception as exc:
            logger.warning("Reranker load failed (%s); proceeding without reranking.", exc)
            self._reranker_failed = True
            return None


@lru_cache(maxsize=1)
def _detect_device() -> str:
    try:
        import torch

        if torch.backends.mps.is_available():
            return "mps"
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    return "cpu"
