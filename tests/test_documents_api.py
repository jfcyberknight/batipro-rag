from fastapi.testclient import TestClient

import main
from audit_db import InMemoryAuditStore, set_audit_store


class _FakeVectorStorage:
    def __init__(self) -> None:
        self.docs = {
            "guide_securite.pdf": 3,
            "soumission.pdf": 2,
        }

    def list_documents(self) -> list[dict]:
        return [
            {"source_id": k, "chunk_count": v}
            for k, v in sorted(self.docs.items())
        ]

    def delete_document(self, source_id: str) -> int:
        return self.docs.pop(source_id, 0)


def test_documents_list_and_delete(monkeypatch) -> None:
    fake_storage = _FakeVectorStorage()
    monkeypatch.setattr(main, "get_vector_storage", lambda: fake_storage)
    client = TestClient(main.app)

    resp = client.get("/api/documents")
    assert resp.status_code == 200
    assert resp.json() == [
        {"source_id": "guide_securite.pdf", "chunk_count": 3},
        {"source_id": "soumission.pdf", "chunk_count": 2},
    ]

    del_resp = client.delete("/api/documents/soumission.pdf")
    assert del_resp.status_code == 200
    assert del_resp.json() == {"source_id": "soumission.pdf", "deleted_chunks": 2}

    not_found = client.delete("/api/documents/inconnu.pdf")
    assert not_found.status_code == 404


def test_reviews_endpoints() -> None:
    store = InMemoryAuditStore()
    entry = store.record_query(
        {
            "sanitized_question": "Accident CNESST",
            "answer": "Suivre le protocole SST.",
            "review_status": "pending_human_review",
            "requires_human_review": True,
            "review_reasons": ["keyword_accident", "keyword_cnesst"],
            "llm_model": "gemini-2.5-flash",
        }
    )
    set_audit_store(store)
    try:
        client = TestClient(main.app)
        list_resp = client.get("/api/reviews", params={"status": "pending_human_review"})
        assert list_resp.status_code == 200
        assert len(list_resp.json()) == 1

        patch_resp = client.patch(
            f"/api/reviews/{entry['id']}",
            json={"status": "approved", "reviewer_note": "OK SST"},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["review_status"] == "approved"
    finally:
        set_audit_store(None)
