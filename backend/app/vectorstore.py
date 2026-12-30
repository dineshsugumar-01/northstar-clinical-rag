"""Persistent ChromaDB vector store + BM25 lexical index + Reciprocal Rank Fusion."""

from __future__ import annotations

import logging
import math
import pickle
import re
from pathlib import Path
from typing import Any, Literal

from langchain_chroma import Chroma
from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.audit import AuditStore
from app.config import Settings
from app.embeddings import EmbeddingManager
from app.ingestion import load_document, split_documents
from app.schemas import ChunkPreview, RetrievedChunk

logger = logging.getLogger(__name__)

COLLECTION_NAME = "northstar_medical_rag"


def _tokenize(text: str) -> list[str]:
    """Medical-friendly tokenizer preserving hyphenated IDs like NSH-C002 and alphanumeric terms."""
    tokens = re.findall(r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*", text.lower())
    expanded: list[str] = []
    for t in tokens:
        expanded.append(t)
        if "-" in t:
            expanded.extend(t.split("-"))
    return expanded


def _sigmoid(x: float) -> float:
    x_clamped = max(-20.0, min(20.0, x))
    return 1.0 / (1.0 + math.exp(-x_clamped))


class HybridVectorStore:
    """Manages persistent ChromaDB dense store, BM25 sparse index, and hybrid RRF fusion."""

    def __init__(
        self,
        settings: Settings,
        embedding_manager: EmbeddingManager,
        audit_store: AuditStore,
    ) -> None:
        self.settings = settings
        self.emb = embedding_manager
        self.audit = audit_store
        self.chroma_dir: Path = settings.resolve_path(settings.chroma_persist_dir)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.bm25_path: Path = self.chroma_dir.parent / "bm25_index.pkl"

        self._chroma: Chroma | None = None
        self._bm25: BM25Okapi | None = None
        self._bm25_docs: list[Document] = []
        self._load_bm25()

    @property
    def chroma(self) -> Chroma:
        if self._chroma is None:
            self._chroma = Chroma(
                collection_name=COLLECTION_NAME,
                persist_directory=str(self.chroma_dir),
                embedding_function=self.emb.get_embeddings(),
                collection_metadata={"hnsw:space": "cosine"},
            )
        return self._chroma

    def _save_bm25(self) -> None:
        self.bm25_path.parent.mkdir(parents=True, exist_ok=True)
        with self.bm25_path.open("wb") as f:
            pickle.dump(self._bm25_docs, f)

    def _load_bm25(self) -> None:
        if self.bm25_path.exists():
            try:
                with self.bm25_path.open("rb") as f:
                    self._bm25_docs = pickle.load(f)
                if self._bm25_docs:
                    corpus = [_tokenize(d.page_content + " " + str(d.metadata.get("doc_id", ""))) for d in self._bm25_docs]
                    self._bm25 = BM25Okapi(corpus)
            except Exception as exc:
                logger.warning("Failed to load BM25 cache (%s); will rebuild on next sync.", exc)
                self._bm25_docs = []
                self._bm25 = None

    def _rebuild_bm25_from_docs(self, docs: list[Document]) -> None:
        self._bm25_docs = docs
        if docs:
            corpus = [
                _tokenize(
                    f"{d.metadata.get('doc_id', '')} {d.metadata.get('section', '')} {d.page_content}"
                )
                for d in docs
            ]
            self._bm25 = BM25Okapi(corpus)
        else:
            self._bm25 = None
        self._save_bm25()

    def _sync_bm25_from_chroma(self) -> None:
        data = self.chroma.get(include=["documents", "metadatas"])
        docs: list[Document] = []
        for text, meta in zip(data.get("documents", []), data.get("metadatas", [])):
            docs.append(Document(page_content=text, metadata=meta or {}))
        self._rebuild_bm25_from_docs(docs)

    def chunk_count(self) -> int:
        try:
            if self._bm25_docs:
                return len(self._bm25_docs)
            data = self.chroma.get(include=[])
            return len(data.get("ids", []))
        except Exception:
            return 0

    def ingest_file(
        self,
        path: Path,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        force: bool = False,
    ) -> dict[str, Any]:
        c_size = chunk_size or self.settings.chunk_size
        c_overlap = chunk_overlap if chunk_overlap is not None else self.settings.chunk_overlap

        raw_docs, summary = load_document(path)
        doc_id = summary["doc_id"]
        existing = self.audit.get_document(doc_id)

        if existing and not force and existing["content_hash"] == summary["content_hash"]:
            return {"status": "skipped", "reason": "unchanged_hash", **existing}

        # Delete previous chunks for this doc_id before upserting
        try:
            self.chroma.delete(where={"doc_id": doc_id})
        except Exception:
            pass

        chunks = split_documents(raw_docs, chunk_size=c_size, chunk_overlap=c_overlap)
        if not chunks:
            raise ValueError(f"No extractable text found in {path.name}")

        ids = [str(ch.metadata["chunk_id"]) for ch in chunks]
        self.chroma.add_documents(documents=chunks, ids=ids)

        summary["chunk_count"] = len(chunks)
        self.audit.upsert_document(summary)
        self._sync_bm25_from_chroma()
        return {"status": "indexed", "chunk_size": c_size, "chunk_overlap": c_overlap, **summary}

    def ingest_directory(
        self,
        directory: Path,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        force: bool = False,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        if not directory.exists():
            return results
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in {".pdf", ".docx", ".md", ".txt"}:
                try:
                    results.append(
                        self.ingest_file(
                            path,
                            chunk_size=chunk_size,
                            chunk_overlap=chunk_overlap,
                            force=force,
                        )
                    )
                except Exception as exc:
                    logger.exception("Failed ingesting %s", path)
                    results.append({"status": "error", "source": path.name, "error": str(exc)})
        return results

    def delete_document(self, doc_id: str) -> bool:
        try:
            self.chroma.delete(where={"doc_id": doc_id})
        except Exception:
            pass
        removed = self.audit.delete_document(doc_id)
        self._sync_bm25_from_chroma()
        return removed

    def list_chunks(self, doc_id: str | None = None, limit: int = 200) -> list[ChunkPreview]:
        if not self._bm25_docs:
            self._sync_bm25_from_chroma()
        docs = self._bm25_docs
        if doc_id:
            docs = [d for d in docs if str(d.metadata.get("doc_id", "")).upper() == doc_id.upper()]
        previews: list[ChunkPreview] = []
        for d in docs[:limit]:
            m = d.metadata
            previews.append(
                ChunkPreview(
                    chunk_id=str(m.get("chunk_id", "")),
                    doc_id=str(m.get("doc_id", "")),
                    source=str(m.get("source", "")),
                    page=int(m.get("page", 1)),
                    section=str(m.get("section", "General")),
                    category=str(m.get("category", "general")),
                    content=d.page_content,
                    char_count=len(d.page_content),
                )
            )
        return previews

    def _build_chroma_filter(
        self, category_filter: str | None, doc_id_filter: str | None
    ) -> dict[str, Any] | None:
        clauses = []
        if category_filter:
            clauses.append({"category": category_filter})
        if doc_id_filter:
            clauses.append({"doc_id": doc_id_filter})
        if not clauses:
            return None
        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        mode: Literal["hybrid", "dense", "bm25"] = "hybrid",
        dense_weight: float | None = None,
        bm25_weight: float | None = None,
        use_reranker: bool | None = None,
        category_filter: str | None = None,
        doc_id_filter: str | None = None,
    ) -> tuple[list[RetrievedChunk], dict[str, float]]:
        """Run dense + BM25 hybrid retrieval with RRF fusion and optional cross-encoder reranking."""
        import time

        t0 = time.perf_counter()
        final_k = top_k or self.settings.final_top_k
        d_weight = self.settings.dense_weight if dense_weight is None else dense_weight
        b_weight = self.settings.bm25_weight if bm25_weight is None else bm25_weight
        rerank_enabled = self.settings.enable_reranker if use_reranker is None else use_reranker

        dense_k = max(self.settings.dense_top_k, final_k * 2)
        bm25_k = max(self.settings.bm25_top_k, final_k * 2)

        candidates: dict[str, dict[str, Any]] = {}
        chroma_filter = self._build_chroma_filter(category_filter, doc_id_filter)
        rrf_c = 60.0

        # 1. Dense retrieval (Chroma cosine similarity)
        if mode in ("hybrid", "dense"):
            try:
                kwargs: dict[str, Any] = {"k": dense_k}
                if chroma_filter:
                    kwargs["filter"] = chroma_filter
                dense_hits = self.chroma.similarity_search_with_score(query, **kwargs)
                for rank, (doc, distance) in enumerate(dense_hits, start=1):
                    cid = str(doc.metadata.get("chunk_id", f"d-{rank}"))
                    # Chroma cosine distance in [0, 2]; convert to similarity in [0, 1]
                    sim = max(0.0, min(1.0, 1.0 - float(distance)))
                    entry = candidates.setdefault(
                        cid,
                        {"doc": doc, "dense": None, "bm25": None, "rrf": 0.0},
                    )
                    entry["dense"] = round(sim, 4)
                    entry["rrf"] += d_weight * (1.0 / (rrf_c + rank))
            except Exception as exc:
                logger.warning("Dense retrieval error: %s", exc)

        # 2. Sparse retrieval (BM25Okapi)
        if mode in ("hybrid", "bm25"):
            if self._bm25 is None:
                self._sync_bm25_from_chroma()
            if self._bm25 is not None and self._bm25_docs:
                q_tokens = _tokenize(query)
                scores = self._bm25.get_scores(q_tokens)
                ranked_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
                bm25_rank = 0
                for idx in ranked_idx:
                    score = float(scores[idx])
                    if score <= 0:
                        continue
                    doc = self._bm25_docs[idx]
                    if category_filter and doc.metadata.get("category") != category_filter:
                        continue
                    if doc_id_filter and doc.metadata.get("doc_id") != doc_id_filter:
                        continue
                    bm25_rank += 1
                    cid = str(doc.metadata.get("chunk_id", f"b-{idx}"))
                    entry = candidates.setdefault(
                        cid,
                        {"doc": doc, "dense": None, "bm25": None, "rrf": 0.0},
                    )
                    entry["bm25"] = round(score, 4)
                    entry["rrf"] += b_weight * (1.0 / (rrf_c + bm25_rank))
                    if bm25_rank >= bm25_k:
                        break

        retrieve_ms = (time.perf_counter() - t0) * 1000.0

        # Order fused candidates by RRF score
        fused = sorted(candidates.values(), key=lambda x: x["rrf"], reverse=True)
        pool = fused[: max(final_k * 3, 12)]

        # 3. Cross-Encoder reranking
        t_rr = time.perf_counter()
        reranker = self.emb.get_reranker() if (rerank_enabled and pool) else None
        if reranker is not None:
            pairs = [(query, item["doc"].page_content) for item in pool]
            raw_scores = reranker.predict(pairs)
            for item, raw_s in zip(pool, raw_scores):
                val = float(raw_s)
                item["rerank"] = round(val, 4)
                item["norm"] = round(_sigmoid(val), 4)
            pool.sort(key=lambda x: x["rerank"], reverse=True)
        else:
            max_bm25 = max((x["bm25"] or 0.0) for x in pool) if pool else 1.0
            max_bm25 = max(max_bm25, 1e-6)
            for item in pool:
                item["rerank"] = None
                if item["dense"] is not None and item["bm25"] is not None:
                    norm = 0.65 * item["dense"] + 0.35 * min(1.0, item["bm25"] / max_bm25)
                elif item["dense"] is not None:
                    norm = item["dense"]
                else:
                    norm = min(1.0, (item["bm25"] or 0.0) / max_bm25)
                item["norm"] = round(max(0.0, min(1.0, norm)), 4)
            pool.sort(key=lambda x: x["rrf"], reverse=True)

        rerank_ms = (time.perf_counter() - t_rr) * 1000.0

        results: list[RetrievedChunk] = []
        for rank, item in enumerate(pool[:final_k], start=1):
            m = item["doc"].metadata
            results.append(
                RetrievedChunk(
                    chunk_id=str(m.get("chunk_id", f"c-{rank}")),
                    doc_id=str(m.get("doc_id", "UNKNOWN")),
                    source=str(m.get("source", "")),
                    file_type=str(m.get("file_type", "")),
                    page=int(m.get("page", 1)),
                    section=str(m.get("section", "General")),
                    category=str(m.get("category", "general")),
                    version=str(m.get("version", "2.0")),
                    content=item["doc"].page_content,
                    dense_score=item["dense"],
                    bm25_score=item["bm25"],
                    rrf_score=round(item["rrf"], 5),
                    rerank_score=item["rerank"],
                    normalized_score=item["norm"],
                    rank=rank,
                )
            )

        timings = {"retrieve_ms": round(retrieve_ms, 2), "rerank_ms": round(rerank_ms, 2)}
        return results, timings
