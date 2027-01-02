from audit_db import InMemoryAuditStore, estimate_gemini_cost_usd


def test_estimate_gemini_cost_usd() -> None:
    cost = estimate_gemini_cost_usd("gemini-2.5-flash", 1000, 500)
    assert cost == 0.00045


def test_in_memory_audit_store_lifecycle() -> None:
    store = InMemoryAuditStore()
    created = store.record_query(
        {
            "sanitized_question": "Urgent : litige sur le contrat",
            "answer": "Veuillez consulter le service juridique.",
            "sources": ["soumission.pdf"],
            "citations": [{"source": "soumission.pdf", "page_label": "1"}],
            "num_contexts": 1,
            "pii_redactions": 0,
            "requires_human_review": True,
            "review_reasons": ["keyword_urgent", "keyword_litige"],
            "review_status": "pending_human_review",
            "llm_model": "gemini-2.5-flash",
            "input_tokens": 120,
            "output_tokens": 45,
            "estimated_cost_usd": 0.000045,
        }
    )

    pending = store.list_reviews(status="pending_human_review")
    assert len(pending) == 1
    assert pending[0]["id"] == created["id"]

    updated = store.update_review_status(
        created["id"],
        status="approved",
        reviewer_note="Validé par le chargé de projet.",
    )
    assert updated is not None
    assert updated["review_status"] == "approved"
    assert updated["reviewer_note"] == "Validé par le chargé de projet."
    assert store.list_reviews(status="pending_human_review") == []
