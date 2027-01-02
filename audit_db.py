from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import psycopg
from psycopg.rows import dict_row

# Approximate Gemini pricing (USD per 1M tokens) for cost visibility in audit logs.
_MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
    "gemini-2.0-flash": (0.10, 0.40),
}

_MIGRATION_PATH = Path(__file__).parent / "migrations" / "001_create_rag_audit.sql"


def estimate_gemini_cost_usd(
    model: str,
    input_tokens: int,
    output_tokens: int,
) -> float:
    """Estimate USD cost for a Gemini generation call."""
    input_rate, output_rate = _MODEL_PRICING_PER_1M.get(model, (0.15, 0.60))
    cost = (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000
    return round(cost, 6)


class AuditStore(Protocol):
    """Persistence interface for Loi 25 RAG audit logs and human review state."""

    def record_query(self, record: dict[str, Any]) -> dict[str, Any]: ...

    def list_reviews(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]: ...

    def update_review_status(
        self,
        query_id: str,
        *,
        status: str,
        reviewer_note: str | None = None,
    ) -> dict[str, Any] | None: ...


class InMemoryAuditStore:
    """In-memory fallback store used for unit tests or when DATABASE_URL is unset."""

    def __init__(self) -> None:
        self._records: dict[str, dict[str, Any]] = {}

    def record_query(self, record: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        query_id = record.get("id") or str(uuid.uuid4())
        entry = {
            **record,
            "id": str(query_id),
            "created_at": record.get("created_at") or now,
            "updated_at": record.get("updated_at") or now,
        }
        self._records[entry["id"]] = entry
        return entry

    def list_reviews(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        items = list(self._records.values())
        if status:
            items = [item for item in items if item.get("review_status") == status]
        items.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return items[:limit]

    def update_review_status(
        self,
        query_id: str,
        *,
        status: str,
        reviewer_note: str | None = None,
    ) -> dict[str, Any] | None:
        entry = self._records.get(query_id)
        if entry is None:
            return None
        entry["review_status"] = status
        entry["reviewer_note"] = reviewer_note
        entry["updated_at"] = datetime.now(UTC).isoformat()
        return entry


class PostgresAuditStore:
    """PostgreSQL-backed Loi 25 audit log and human review store."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        self._ensure_schema()

    def _connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(self.database_url, row_factory=dict_row)

    def _ensure_schema(self) -> None:
        sql = _MIGRATION_PATH.read_text(encoding="utf-8")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(sql)
            conn.commit()

    @staticmethod
    def _serialize_row(row: dict[str, Any]) -> dict[str, Any]:
        serialized = dict(row)
        serialized["id"] = str(serialized["id"])
        for key in ("estimated_amount_cad", "estimated_cost_usd"):
            if serialized.get(key) is not None:
                serialized[key] = float(serialized[key])
        for key in ("created_at", "updated_at"):
            val = serialized.get(key)
            if isinstance(val, datetime):
                serialized[key] = val.isoformat()
        return serialized

    def record_query(self, record: dict[str, Any]) -> dict[str, Any]:
        query_id = str(record.get("id") or uuid.uuid4())
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO rag_audit_logs (
                    id, sanitized_question, answer, sources, citations,
                    num_contexts, pii_redactions, estimated_amount_cad,
                    requires_human_review, review_reasons, review_status,
                    reviewer_note, llm_model, input_tokens, output_tokens,
                    estimated_cost_usd
                )
                VALUES (
                    %(id)s, %(sanitized_question)s, %(answer)s,
                    %(sources)s::jsonb, %(citations)s::jsonb,
                    %(num_contexts)s, %(pii_redactions)s, %(estimated_amount_cad)s,
                    %(requires_human_review)s, %(review_reasons)s::jsonb,
                    %(review_status)s, %(reviewer_note)s, %(llm_model)s,
                    %(input_tokens)s, %(output_tokens)s, %(estimated_cost_usd)s
                )
                RETURNING *
                """,
                {
                    "id": query_id,
                    "sanitized_question": record["sanitized_question"],
                    "answer": record["answer"],
                    "sources": json.dumps(record.get("sources", [])),
                    "citations": json.dumps(record.get("citations", [])),
                    "num_contexts": int(record.get("num_contexts", 0)),
                    "pii_redactions": int(record.get("pii_redactions", 0)),
                    "estimated_amount_cad": record.get("estimated_amount_cad"),
                    "requires_human_review": bool(record.get("requires_human_review", False)),
                    "review_reasons": json.dumps(record.get("review_reasons", [])),
                    "review_status": record.get("review_status", "auto_approved"),
                    "reviewer_note": record.get("reviewer_note"),
                    "llm_model": record.get("llm_model", "gemini-3.5-flash-lite"),
                    "input_tokens": int(record.get("input_tokens", 0)),
                    "output_tokens": int(record.get("output_tokens", 0)),
                    "estimated_cost_usd": float(record.get("estimated_cost_usd", 0.0)),
                },
            )
            row = cur.fetchone()
            conn.commit()
        return self._serialize_row(row or {**record, "id": query_id})

    def list_reviews(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn, conn.cursor() as cur:
            if status:
                cur.execute(
                    """
                    SELECT * FROM rag_audit_logs
                    WHERE review_status = %s
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (status, limit),
                )
            else:
                cur.execute(
                    """
                    SELECT * FROM rag_audit_logs
                    ORDER BY created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
            rows = cur.fetchall()
        return [self._serialize_row(row) for row in rows]

    def update_review_status(
        self,
        query_id: str,
        *,
        status: str,
        reviewer_note: str | None = None,
    ) -> dict[str, Any] | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE rag_audit_logs
                SET review_status = %s,
                    reviewer_note = %s,
                    updated_at = NOW()
                WHERE id = %s::uuid
                RETURNING *
                """,
                (status, reviewer_note, query_id),
            )
            row = cur.fetchone()
            conn.commit()
        return self._serialize_row(row) if row else None


_audit_store: AuditStore | None = None


def get_audit_store() -> AuditStore:
    """Return a lazily initialized PostgresAuditStore or InMemoryAuditStore fallback."""
    global _audit_store
    if _audit_store is None:
        database_url = os.getenv("DATABASE_URL", "").strip()
        if database_url:
            _audit_store = PostgresAuditStore(database_url)
        else:
            _audit_store = InMemoryAuditStore()
    return _audit_store


def set_audit_store(store: AuditStore | None) -> None:
    """Override the global audit store (useful for tests)."""
    global _audit_store
    _audit_store = store
