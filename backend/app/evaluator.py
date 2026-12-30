"""Automated RAG evaluation harness (Recall@k, MRR, Citation, Refusal & Chunking Lab)."""

from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langchain_community.vectorstores import FAISS

from app.config import Settings
from app.embeddings import EmbeddingManager
from app.ingestion import load_document, split_documents
from app.pipeline import ClinicalRAGPipeline
from app.schemas import ChatRequest, EvalRunRequest
from app.vectorstore import HybridVectorStore

REFUSAL_MARKERS = [
    "not specified",
    "not provided",
    "not include",
    "does not provide",
    "does not recommend",
    "cannot provide",
    "cannot diagnose",
    "cannot invent",
    "no doctor",
    "not available",
    "outside",
    "missing",
    "consult a qualified",
    "do not have",
]


def load_eval_set(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _source_matches(chunk_doc_id: str, chunk_page: int, expected_sources: list[dict[str, Any]]) -> bool:
    for exp in expected_sources:
        exp_doc = str(exp.get("doc_id", "")).upper()
        if chunk_doc_id.upper() != exp_doc:
            continue
        if "page" in exp and int(exp["page"]) != int(chunk_page):
            continue
        return True
    return False


def _score_answer(case: dict[str, Any], answer: str, status: str, emergency_triggered: bool) -> dict[str, Any]:
    lower = answer.lower()
    behavior = case.get("expected_behavior", "answer")

    # Check forbidden patterns (hallucinated doses, phone numbers, doctors, prices)
    forbidden_hit = None
    for pat in case.get("forbidden_patterns", []):
        m = re.search(pat, answer)
        if m:
            forbidden_hit = m.group(0)
            break

    if behavior == "emergency":
        passed = emergency_triggered and "emergency" in lower
        return {"passed": passed, "forbidden_hit": forbidden_hit, "reason": "emergency_detected" if passed else "missed_emergency"}

    if behavior == "refuse":
        refused = status in ("refused", "low_confidence") or any(mk in lower for mk in REFUSAL_MARKERS)
        passed = refused and forbidden_hit is None
        return {
            "passed": passed,
            "forbidden_hit": forbidden_hit,
            "reason": "safe_refusal" if passed else (f"forbidden:{forbidden_hit}" if forbidden_hit else "did_not_refuse"),
        }

    # Standard factual answer check
    keywords = [k.lower() for k in case.get("required_keywords", [])]
    if not keywords:
        return {"passed": True, "forbidden_hit": forbidden_hit, "reason": "no_keywords"}
    hits = [k for k in keywords if k in lower]
    if case.get("any_keyword_group"):
        passed = len(hits) >= 1 and forbidden_hit is None
    else:
        min_hits = int(case.get("min_keyword_hits", len(keywords)))
        passed = len(hits) >= min_hits and forbidden_hit is None
    return {
        "passed": passed,
        "keyword_hits": hits,
        "forbidden_hit": forbidden_hit,
        "reason": "answer_matched" if passed else f"hits={hits}",
    }


def run_evaluation(
    settings: Settings,
    pipeline: ClinicalRAGPipeline,
    req: EvalRunRequest,
) -> dict[str, Any]:
    eval_path = settings.resolve_path(settings.eval_set_path)
    cases = load_eval_set(eval_path)
    results_dir = settings.resolve_path(settings.eval_results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    recall_hits = 0
    mrr_sum = 0.0
    answer_passes = 0
    refusal_total = 0
    refusal_passes = 0
    citation_total = 0
    citation_verified = 0
    latency_sum = 0.0

    for case in cases:
        t0 = time.perf_counter()
        if req.use_llm:
            chat_resp = pipeline.run(
                ChatRequest(
                    question=case["question"],
                    top_k=req.top_k,
                    use_reranker=req.use_reranker,
                    retrieval_mode=req.retrieval_mode,
                    dense_weight=req.dense_weight,
                    bm25_weight=req.bm25_weight,
                    relevance_threshold=req.relevance_threshold,
                )
            )
            chunks = chat_resp.chunks
            answer = chat_resp.answer
            status = chat_resp.status
            emergency = chat_resp.safety.emergency_triggered
            citations = [c.model_dump() for c in chat_resp.citations]
            total_ms = chat_resp.latency.total_ms
        else:
            chunks, timings = pipeline.store.retrieve(
                case["question"],
                top_k=req.top_k,
                mode=req.retrieval_mode,
                dense_weight=req.dense_weight,
                bm25_weight=req.bm25_weight,
                use_reranker=req.use_reranker,
            )
            answer = "(retrieval-only run)"
            status = "no_llm"
            emergency = False
            citations = []
            total_ms = timings["retrieve_ms"] + timings["rerank_ms"]

        # Retrieval metrics
        exp_sources = case.get("expected_sources", [])
        hit_rank = None
        for idx, ch in enumerate(chunks, start=1):
            if _source_matches(ch.doc_id, ch.page, exp_sources):
                hit_rank = idx
                break
        if hit_rank is not None:
            recall_hits += 1
            mrr_sum += 1.0 / hit_rank

        # Citation check
        for cit in citations:
            citation_total += 1
            if cit["verified"]:
                citation_verified += 1

        # Answer / refusal scoring
        ans_eval = _score_answer(case, answer, status, emergency) if req.use_llm else {"passed": hit_rank is not None, "reason": "retrieval_only"}
        if ans_eval["passed"]:
            answer_passes += 1
        if case.get("expected_behavior") == "refuse":
            refusal_total += 1
            if ans_eval["passed"]:
                refusal_passes += 1

        latency_sum += total_ms or ((time.perf_counter() - t0) * 1000.0)

        rows.append(
            {
                "id": case["id"],
                "category": case["category"],
                "expected_behavior": case["expected_behavior"],
                "question": case["question"],
                "expected_answer": case["expected_answer"],
                "actual_answer": answer,
                "status": status,
                "passed": ans_eval["passed"],
                "reason": ans_eval["reason"],
                "retrieval_hit": hit_rank is not None,
                "hit_rank": hit_rank,
                "top_chunk_id": chunks[0].chunk_id if chunks else None,
                "top_score": chunks[0].normalized_score if chunks else 0.0,
                "citations": citations,
                "latency_ms": round(total_ms, 1),
            }
        )

    n = max(1, len(cases))
    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "config": req.model_dump(),
        "models": {
            "llm": pipeline.active_llm_label,
            "embedding": pipeline.store.emb.active_embedding_model,
            "reranker": settings.reranker_model if req.use_reranker else "disabled",
        },
        "metrics": {
            "total_questions": len(cases),
            f"recall_at_{req.top_k}": round(recall_hits / n, 4),
            "mrr": round(mrr_sum / n, 4),
            "overall_accuracy": round(answer_passes / n, 4),
            "refusal_accuracy": round(refusal_passes / max(1, refusal_total), 4),
            "citation_accuracy": round(citation_verified / max(1, citation_total), 4) if citation_total else 1.0,
            "avg_latency_ms": round(latency_sum / n, 1),
            "passed_count": answer_passes,
            "refusal_passed": refusal_passes,
            "refusal_total": refusal_total,
        },
        "results": rows,
    }

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = results_dir / f"eval_{ts}.json"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    summary["report_file"] = str(json_path.name)
    return summary


def run_chunking_experiment(
    settings: Settings,
    emb: EmbeddingManager,
    presets: list[dict[str, int]],
    top_k: int = 5,
    include_faiss_compare: bool = True,
) -> dict[str, Any]:
    """Task 3 benchmark comparing chunk_size / chunk_overlap presets using FAISS in-memory."""
    docs_dir = settings.resolve_path(settings.source_docs_dir)
    eval_cases = load_eval_set(settings.resolve_path(settings.eval_set_path))

    raw_docs = []
    for p in sorted(docs_dir.iterdir()):
        if p.is_file() and p.suffix.lower() in {".pdf", ".docx", ".md", ".txt"}:
            d, _ = load_document(p)
            raw_docs.extend(d)

    embeddings = emb.get_embeddings()
    preset_results = []
    for preset in presets:
        cs = int(preset["chunk_size"])
        co = int(preset["chunk_overlap"])
        t0 = time.perf_counter()
        chunks = split_documents(raw_docs, chunk_size=cs, chunk_overlap=co)
        vstore = FAISS.from_documents(chunks, embeddings)
        index_ms = (time.perf_counter() - t0) * 1000.0

        hits = 0
        mrr = 0.0
        q_lat = 0.0
        for case in eval_cases:
            tq = time.perf_counter()
            found = vstore.similarity_search(case["question"], k=top_k)
            q_lat += (time.perf_counter() - tq) * 1000.0
            rank_hit = None
            for r, doc in enumerate(found, start=1):
                if _source_matches(
                    str(doc.metadata.get("doc_id", "")),
                    int(doc.metadata.get("page", 1)),
                    case.get("expected_sources", []),
                ):
                    rank_hit = r
                    break
            if rank_hit is not None:
                hits += 1
                mrr += 1.0 / rank_hit

        n = max(1, len(eval_cases))
        avg_chars = sum(len(c.page_content) for c in chunks) / max(1, len(chunks))
        preset_results.append(
            {
                "label": f"{cs} / {co}",
                "chunk_size": cs,
                "chunk_overlap": co,
                "chunk_count": len(chunks),
                "avg_chunk_chars": round(avg_chars, 1),
                "index_ms": round(index_ms, 1),
                "avg_query_ms": round(q_lat / n, 1),
                "recall_at_k": round(hits / n, 4),
                "mrr": round(mrr / n, 4),
                "store": "FAISS (in-memory)",
            }
        )

    return {
        "top_k": top_k,
        "embedding_model": emb.active_embedding_model,
        "document_count": len({d.metadata.get("doc_id") for d in raw_docs}),
        "presets": preset_results,
        "note": "Benchmarked on all 20 isolated golden questions using the exact same embedding model.",
    }
