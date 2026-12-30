"""Pydantic API schemas for Northstar Clinical RAG."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ProviderChoice = Literal["auto", "gemini", "groq", "nvidia", "ollama"]


class RetrievedChunk(BaseModel):
    chunk_id: str
    doc_id: str
    source: str
    file_type: str
    page: int = 1
    section: str = "General"
    category: str = "general"
    version: str = "2.0"
    content: str
    dense_score: float | None = None
    bm25_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    normalized_score: float = 0.0
    rank: int = 1


class CitationCheck(BaseModel):
    raw_tag: str
    doc_id: str
    page: int | None = None
    verified: bool


class ProviderAttempt(BaseModel):
    task: Literal["generate", "rewrite", "verify"] = "generate"
    provider: str
    model: str
    status: Literal["ok", "error", "skipped_circuit", "unconfigured"]
    latency_ms: float = 0.0
    error: str | None = None


class QueryRewriteInfo(BaseModel):
    enabled: bool = False
    original_query: str = ""
    rewritten_query: str = ""
    provider: str | None = None
    model: str | None = None
    latency_ms: float = 0.0


class JudgeVerdict(BaseModel):
    enabled: bool = False
    supported: bool | None = None
    score: float | None = None
    reason: str | None = None
    provider: str | None = None
    model: str | None = None
    latency_ms: float = 0.0


class SafetyResult(BaseModel):
    emergency_triggered: bool = False
    emergency_categories: list[str] = Field(default_factory=list)
    emergency_message: str | None = None
    matched_terms: list[str] = Field(default_factory=list)
    refusal_reason: str | None = None
    injection_detected: bool = False
    pii_masked: bool = False
    diagnosis_request_detected: bool = False
    dosing_request_detected: bool = False


class LatencyBreakdown(BaseModel):
    guardrails_ms: float = 0.0
    rewrite_ms: float = 0.0
    retrieve_ms: float = 0.0
    rerank_ms: float = 0.0
    generate_ms: float = 0.0
    judge_ms: float = 0.0
    total_ms: float = 0.0


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=12)
    dense_weight: float | None = Field(default=None, ge=0.0, le=1.0)
    bm25_weight: float | None = Field(default=None, ge=0.0, le=1.0)
    use_reranker: bool | None = None
    relevance_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    category_filter: str | None = None
    doc_id_filter: str | None = None
    retrieval_mode: Literal["hybrid", "dense", "bm25"] = "hybrid"
    preferred_provider: ProviderChoice = "auto"
    enable_query_rewrite: bool | None = None
    enable_safety_judge: bool | None = None


class ChatResponse(BaseModel):
    query_id: str
    question: str
    answer: str
    status: Literal["grounded", "refused", "emergency", "low_confidence", "no_llm"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    citations: list[CitationCheck] = Field(default_factory=list)
    safety: SafetyResult = Field(default_factory=SafetyResult)
    latency: LatencyBreakdown = Field(default_factory=LatencyBreakdown)
    model_info: dict[str, Any] = Field(default_factory=dict)
    provider_used: str | None = None
    model_used: str | None = None
    fallback_chain: list[ProviderAttempt] = Field(default_factory=list)
    query_rewrite: QueryRewriteInfo = Field(default_factory=QueryRewriteInfo)
    judge_verdict: JudgeVerdict = Field(default_factory=JudgeVerdict)


class FeedbackRequest(BaseModel):
    query_id: str
    rating: Literal[1, -1]
    comment: str | None = Field(default=None, max_length=500)


class DocumentInfo(BaseModel):
    doc_id: str
    source: str
    file_path: str
    file_type: str
    category: str
    version: str
    content_hash: str
    page_count: int
    chunk_count: int
    char_count: int
    indexed_at: str


class IngestRequest(BaseModel):
    chunk_size: int | None = Field(default=None, ge=150, le=2400)
    chunk_overlap: int | None = Field(default=None, ge=0, le=600)
    force_reindex: bool = False


class ChunkPreview(BaseModel):
    chunk_id: str
    doc_id: str
    source: str
    page: int
    section: str
    category: str
    content: str
    char_count: int


class LabExperimentRequest(BaseModel):
    presets: list[dict[str, int]] = Field(
        default_factory=lambda: [
            {"chunk_size": 300, "chunk_overlap": 50},
            {"chunk_size": 512, "chunk_overlap": 100},
            {"chunk_size": 800, "chunk_overlap": 150},
            {"chunk_size": 1200, "chunk_overlap": 200},
        ]
    )
    top_k: int = Field(default=5, ge=1, le=10)
    include_faiss_compare: bool = True


class EvalRunRequest(BaseModel):
    use_llm: bool = True
    top_k: int = Field(default=5, ge=1, le=10)
    use_reranker: bool = True
    retrieval_mode: Literal["hybrid", "dense", "bm25"] = "hybrid"
    dense_weight: float = Field(default=0.6, ge=0.0, le=1.0)
    bm25_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    relevance_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    enable_query_rewrite: bool = False
    enable_safety_judge: bool = False
