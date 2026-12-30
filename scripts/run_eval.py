"""CLI Task 5 evaluation runner against the isolated 20-question Golden Evaluation Set."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.audit import AuditStore
from app.config import get_settings
from app.embeddings import EmbeddingManager
from app.evaluator import run_evaluation
from app.pipeline import ClinicalRAGPipeline
from app.schemas import EvalRunRequest
from app.vectorstore import HybridVectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Northstar RAG Golden Evaluation Suite")
    parser.add_argument("--no-llm", action="store_true", help="Evaluate retrieval only (skip LLM generation)")
    parser.add_argument("--no-reranker", action="store_true")
    parser.add_argument("--mode", choices=["hybrid", "dense", "bm25"], default="hybrid")
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    settings = get_settings()
    audit = AuditStore(settings.resolve_path(settings.audit_db_path))
    emb = EmbeddingManager(settings)
    store = HybridVectorStore(settings, emb, audit)
    pipeline = ClinicalRAGPipeline(settings, store, audit)

    req = EvalRunRequest(
        use_llm=not args.no_llm,
        top_k=args.top_k,
        use_reranker=not args.no_reranker,
        retrieval_mode=args.mode,
        dense_weight=settings.dense_weight,
        bm25_weight=settings.bm25_weight,
        relevance_threshold=settings.relevance_threshold,
    )
    print(f"Running 20-question evaluation (mode={req.retrieval_mode}, reranker={req.use_reranker}, llm={req.use_llm})...")
    summary = run_evaluation(settings, pipeline, req)
    m = summary["metrics"]
    print("\n=== Evaluation Summary ===")
    for k, v in m.items():
        print(f"  {k}: {v}")
    print(f"\nReport saved: eval/results/{summary['report_file']}")
    print("\nPer-question breakdown:")
    for r in summary["results"]:
        flag = "PASS" if r["passed"] else "FAIL"
        rhit = f"rank={r['hit_rank']}" if r["retrieval_hit"] else "MISS"
        print(f"  [{flag}] {r['id']} ({r['category']:<18}) | {rhit:<7} | status={r['status']:<14} | {r['reason']}")


if __name__ == "__main__":
    main()
