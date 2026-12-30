"""CLI Task 3 chunking experiment comparing chunk sizes & overlaps on FAISS."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.config import get_settings
from app.embeddings import EmbeddingManager
from app.evaluator import run_chunking_experiment


def main() -> None:
    settings = get_settings()
    emb = EmbeddingManager(settings)
    presets = [
        {"chunk_size": 300, "chunk_overlap": 50},
        {"chunk_size": 512, "chunk_overlap": 100},
        {"chunk_size": 800, "chunk_overlap": 150},
        {"chunk_size": 1200, "chunk_overlap": 200},
    ]
    print("Running Task 3 chunking experiment on isolated 20-question eval set...")
    res = run_chunking_experiment(settings, emb, presets=presets, top_k=5)
    out = settings.resolve_path(settings.eval_results_dir) / "chunking_benchmark.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")

    print(f"\nEmbedding model: {res['embedding_model']} (top_k={res['top_k']})")
    print(f"{'Preset':<12} {'Chunks':>7} {'AvgChars':>9} {'Recall@5':>10} {'MRR':>8} {'IndexMs':>9} {'QueryMs':>9}")
    print("-" * 70)
    for p in res["presets"]:
        print(
            f"{p['label']:<12} {p['chunk_count']:>7} {p['avg_chunk_chars']:>9.1f} "
            f"{p['recall_at_k']:>10.2%} {p['mrr']:>8.3f} {p['index_ms']:>9.1f} {p['avg_query_ms']:>9.1f}"
        )
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
