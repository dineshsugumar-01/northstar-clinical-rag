"""FastAPI server exposing the Northstar Clinical RAG workbench API."""

from __future__ import annotations

import json
import logging
import shutil
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from app.audit import AuditStore
from app.config import get_settings
from app.embeddings import EmbeddingManager
from app.evaluator import load_eval_set, run_chunking_experiment, run_evaluation
from app.ingestion import SUPPORTED_EXTENSIONS
from app.llm_router import MultiProviderLLMRouter
from app.pipeline import ClinicalRAGPipeline
from app.schemas import (
    ChatRequest,
    ChatResponse,
    EvalRunRequest,
    FeedbackRequest,
    IngestRequest,
    LabExperimentRequest,
)
from app.vectorstore import HybridVectorStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

settings = get_settings()
audit_store = AuditStore(settings.resolve_path(settings.audit_db_path))
emb_manager = EmbeddingManager(settings)
vector_store = HybridVectorStore(settings, emb_manager, audit_store)
llm_router = MultiProviderLLMRouter(settings)
rag_pipeline = ClinicalRAGPipeline(settings, vector_store, audit_store, router=llm_router)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    source_dir = settings.resolve_path(settings.source_docs_dir)
    if vector_store.chunk_count() == 0 and source_dir.exists():
        logger.info("Vector store empty — ingesting corpus from %s", source_dir)
        try:
            vector_store.ingest_directory(source_dir)
        except Exception as exc:
            logger.warning("Startup ingestion warning: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version="2.1.0",
    description="Production-grade educational medical RAG API with multi-provider routing (Gemini, Groq, NVIDIA, Ollama), circuit-breaker failover, ChromaDB, BM25 & Cross-Encoder reranking.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _check_ollama_status() -> dict[str, Any]:
    import httpx

    try:
        r = httpx.get(f"{settings.ollama_base_url}/api/tags", timeout=1.5)
        if r.status_code == 200:
            models = [m.get("name", "") for m in r.json().get("models", [])]
            return {"reachable": True, "models": models}
    except Exception:
        pass
    return {"reachable": False, "models": []}


@app.get("/api/health")
def health() -> dict[str, Any]:
    ollama = _check_ollama_status()
    docs = audit_store.list_documents()
    providers = llm_router.status_snapshot()
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "documents_indexed": len(docs),
        "chunks_indexed": vector_store.chunk_count(),
        "embedding_model": emb_manager.active_embedding_model,
        "embedding_provider": settings.embedding_provider,
        "vector_store": settings.vector_store_provider,
        "reranker_enabled": settings.enable_reranker,
        "reranker_model": settings.reranker_model,
        "llm_provider": settings.llm_provider,
        "llm_model": rag_pipeline.active_llm_label,
        "ollama_reachable": ollama["reachable"],
        "ollama_models": ollama["models"],
        "providers": providers,
        "routes": {
            "generate": llm_router.route_chain("generate"),
            "rewrite": llm_router.route_chain("rewrite"),
            "verify": llm_router.route_chain("verify"),
        },
        "defaults": {
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "final_top_k": settings.final_top_k,
            "dense_weight": settings.dense_weight,
            "bm25_weight": settings.bm25_weight,
            "relevance_threshold": settings.relevance_threshold,
            "enable_query_rewrite": settings.enable_query_rewrite,
            "enable_safety_judge": settings.enable_safety_judge,
        },
        "audit_stats": audit_store.stats(),
    }


@app.get("/api/providers")
def get_providers() -> dict[str, Any]:
    return {
        "providers": llm_router.status_snapshot(),
        "routes": {
            "generate": llm_router.route_chain("generate"),
            "rewrite": llm_router.route_chain("rewrite"),
            "verify": llm_router.route_chain("verify"),
        },
        "circuit_breaker": {
            "failure_threshold": settings.circuit_breaker_failure_threshold,
            "cooldown_seconds": settings.circuit_breaker_cooldown_seconds,
            "timeout_seconds": settings.provider_timeout_seconds,
        },
    }


@app.post("/api/providers/probe")
def probe_providers() -> dict[str, Any]:
    return {
        "probes": llm_router.probe_all(),
        "providers": llm_router.status_snapshot(),
    }


@app.post("/api/providers/{provider}/trip")
def trip_provider(provider: str) -> dict[str, Any]:
    try:
        llm_router.trip_provider(provider)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "tripped", "provider": provider, "providers": llm_router.status_snapshot()}


@app.post("/api/providers/reset")
def reset_providers(provider: str | None = Query(default=None)) -> dict[str, Any]:
    llm_router.reset_provider(provider)
    return {"status": "reset", "provider": provider or "all", "providers": llm_router.status_snapshot()}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    return rag_pipeline.run(req)


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    async def event_gen():
        async for evt in rag_pipeline.stream(req):
            yield {
                "event": evt["event"],
                "data": json.dumps(evt["data"]),
            }

    return EventSourceResponse(event_gen())


@app.post("/api/feedback")
def feedback(req: FeedbackRequest) -> dict[str, Any]:
    ok = audit_store.set_feedback(req.query_id, req.rating, req.comment)
    if not ok:
        raise HTTPException(status_code=404, detail="Query ID not found")
    return {"status": "saved", "query_id": req.query_id, "rating": req.rating}


@app.get("/api/documents")
def list_documents() -> dict[str, Any]:
    docs = audit_store.list_documents()
    return {
        "documents": docs,
        "total_documents": len(docs),
        "total_chunks": vector_store.chunk_count(),
    }


@app.get("/api/documents/{doc_id}/chunks")
def get_doc_chunks(doc_id: str, limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
    chunks = vector_store.list_chunks(doc_id=doc_id, limit=limit)
    return {"doc_id": doc_id, "chunks": [c.model_dump() for c in chunks]}


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    chunk_size: int | None = Query(default=None, ge=150, le=2400),
    chunk_overlap: int | None = Query(default=None, ge=0, le=600),
) -> dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename")
    safe_name = Path(file.filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file format '{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        )
    uploads_dir = settings.resolve_path(settings.uploads_dir)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    dest = uploads_dir / safe_name
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    try:
        res = vector_store.ingest_file(
            dest,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            force=True,
        )
        return res
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to ingest document: {exc}") from exc


@app.post("/api/documents/reindex")
def reindex_corpus(req: IngestRequest) -> dict[str, Any]:
    source_dir = settings.resolve_path(settings.source_docs_dir)
    uploads_dir = settings.resolve_path(settings.uploads_dir)
    results = vector_store.ingest_directory(
        source_dir,
        chunk_size=req.chunk_size,
        chunk_overlap=req.chunk_overlap,
        force=req.force_reindex,
    )
    if uploads_dir.exists():
        results.extend(
            vector_store.ingest_directory(
                uploads_dir,
                chunk_size=req.chunk_size,
                chunk_overlap=req.chunk_overlap,
                force=req.force_reindex,
            )
        )
    return {
        "results": results,
        "total_chunks": vector_store.chunk_count(),
    }


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str) -> dict[str, Any]:
    doc = audit_store.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found")
    vector_store.delete_document(doc_id)
    return {"status": "deleted", "doc_id": doc_id, "total_chunks": vector_store.chunk_count()}


@app.get("/api/audit")
def get_audit_logs(limit: int = Query(default=40, ge=1, le=200)) -> dict[str, Any]:
    return {
        "stats": audit_store.stats(),
        "logs": audit_store.list_queries(limit=limit),
    }


@app.get("/api/eval/questions")
def get_eval_questions() -> dict[str, Any]:
    cases = load_eval_set(settings.resolve_path(settings.eval_set_path))
    return {"questions": cases, "count": len(cases)}


@app.get("/api/eval/latest")
def get_latest_eval() -> dict[str, Any]:
    res_dir = settings.resolve_path(settings.eval_results_dir)
    if not res_dir.exists():
        return {"report": None}
    files = sorted(res_dir.glob("eval_*.json"), reverse=True)
    if not files:
        return {"report": None}
    data = json.loads(files[0].read_text(encoding="utf-8"))
    data["report_file"] = files[0].name
    return {"report": data}


@app.post("/api/eval/run")
def run_eval_endpoint(req: EvalRunRequest) -> dict[str, Any]:
    return run_evaluation(settings, rag_pipeline, req)


@app.post("/api/lab/chunking-benchmark")
def run_lab_benchmark(req: LabExperimentRequest) -> dict[str, Any]:
    return run_chunking_experiment(
        settings,
        emb_manager,
        presets=req.presets,
        top_k=req.top_k,
        include_faiss_compare=req.include_faiss_compare,
    )
