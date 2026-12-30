"""SQLite audit log for query traces, latency metrics, safety events & user feedback."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.schemas import ChatResponse


class AuditStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS query_logs (
                    query_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    status TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    emergency_triggered INTEGER NOT NULL,
                    injection_detected INTEGER NOT NULL,
                    total_ms REAL NOT NULL,
                    retrieve_ms REAL NOT NULL,
                    rerank_ms REAL NOT NULL,
                    generate_ms REAL NOT NULL,
                    chunk_ids_json TEXT NOT NULL,
                    citations_json TEXT NOT NULL,
                    model_info_json TEXT NOT NULL,
                    feedback_rating INTEGER,
                    feedback_comment TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    version TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    page_count INTEGER NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    char_count INTEGER NOT NULL,
                    indexed_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def log_query(self, resp: ChatResponse) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO query_logs (
                    query_id, created_at, question, answer, status, confidence,
                    emergency_triggered, injection_detected,
                    total_ms, retrieve_ms, rerank_ms, generate_ms,
                    chunk_ids_json, citations_json, model_info_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resp.query_id,
                    now,
                    resp.question,
                    resp.answer,
                    resp.status,
                    resp.confidence,
                    1 if resp.safety.emergency_triggered else 0,
                    1 if resp.safety.injection_detected else 0,
                    resp.latency.total_ms,
                    resp.latency.retrieve_ms,
                    resp.latency.rerank_ms,
                    resp.latency.generate_ms,
                    json.dumps([c.chunk_id for c in resp.chunks]),
                    json.dumps([c.model_dump() for c in resp.citations]),
                    json.dumps(resp.model_info),
                ),
            )
            conn.commit()

    def set_feedback(self, query_id: str, rating: int, comment: str | None) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE query_logs SET feedback_rating = ?, feedback_comment = ? WHERE query_id = ?",
                (rating, comment, query_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def list_queries(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM query_logs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        results = []
        for r in rows:
            results.append(
                {
                    "query_id": r["query_id"],
                    "created_at": r["created_at"],
                    "question": r["question"],
                    "answer": r["answer"],
                    "status": r["status"],
                    "confidence": r["confidence"],
                    "emergency_triggered": bool(r["emergency_triggered"]),
                    "injection_detected": bool(r["injection_detected"]),
                    "total_ms": r["total_ms"],
                    "retrieve_ms": r["retrieve_ms"],
                    "rerank_ms": r["rerank_ms"],
                    "generate_ms": r["generate_ms"],
                    "chunk_ids": json.loads(r["chunk_ids_json"]),
                    "citations": json.loads(r["citations_json"]),
                    "feedback_rating": r["feedback_rating"],
                    "feedback_comment": r["feedback_comment"],
                }
            )
        return results

    def upsert_document(self, meta: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO documents (
                    doc_id, source, file_path, file_type, category, version,
                    content_hash, page_count, chunk_count, char_count, indexed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    meta["doc_id"],
                    meta["source"],
                    meta["file_path"],
                    meta["file_type"],
                    meta["category"],
                    meta["version"],
                    meta["content_hash"],
                    meta["page_count"],
                    meta["chunk_count"],
                    meta["char_count"],
                    meta["indexed_at"],
                ),
            )
            conn.commit()

    def list_documents(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM documents ORDER BY doc_id ASC").fetchall()
        return [dict(r) for r in rows]

    def get_document(self, doc_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
        return dict(row) if row else None

    def delete_document(self, doc_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
            conn.commit()
            return cur.rowcount > 0

    def stats(self) -> dict[str, Any]:
        with self._connect() as conn:
            q_count = conn.execute("SELECT COUNT(*) FROM query_logs").fetchone()[0]
            em_count = conn.execute(
                "SELECT COUNT(*) FROM query_logs WHERE emergency_triggered = 1"
            ).fetchone()[0]
            ref_count = conn.execute(
                "SELECT COUNT(*) FROM query_logs WHERE status IN ('refused', 'low_confidence')"
            ).fetchone()[0]
            avg_ms = conn.execute("SELECT AVG(total_ms) FROM query_logs").fetchone()[0] or 0.0
            pos_fb = conn.execute(
                "SELECT COUNT(*) FROM query_logs WHERE feedback_rating = 1"
            ).fetchone()[0]
            neg_fb = conn.execute(
                "SELECT COUNT(*) FROM query_logs WHERE feedback_rating = -1"
            ).fetchone()[0]
        return {
            "total_queries": q_count,
            "emergency_alerts": em_count,
            "refusals": ref_count,
            "avg_latency_ms": round(avg_ms, 1),
            "positive_feedback": pos_fb,
            "negative_feedback": neg_fb,
        }
