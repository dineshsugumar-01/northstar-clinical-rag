"""CLI script to ingest all medical knowledge base documents into ChromaDB + BM25."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.audit import AuditStore
from app.config import get_settings
from app.embeddings import EmbeddingManager
from app.vectorstore import HybridVectorStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest Northstar documents into ChromaDB + BM25")
    parser.add_argument("--chunk-size", type=int, default=None)
    parser.add_argument("--chunk-overlap", type=int, default=None)
    parser.add_argument("--force", action="store_true", help="Re-index even if file SHA-256 is unchanged")
    args = parser.parse_args()

    settings = get_settings()
    audit = AuditStore(settings.resolve_path(settings.audit_db_path))
    emb = EmbeddingManager(settings)
    store = HybridVectorStore(settings, emb, audit)

    docs_dir = settings.resolve_path(settings.source_docs_dir)
    print(f"Ingesting from: {docs_dir}")
    print(f"Embedding provider: {settings.embedding_provider} ({emb.active_embedding_model})")
    results = store.ingest_directory(
        docs_dir,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        force=args.force,
    )
    for r in results:
        print(f"  - [{r.get('status')}] {r.get('source')} -> {r.get('chunk_count', '-')} chunks (doc_id={r.get('doc_id', '-')})")
    print(f"Total indexed chunks: {store.chunk_count()}")


if __name__ == "__main__":
    main()
