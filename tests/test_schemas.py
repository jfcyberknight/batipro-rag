import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from custom_types import (
    RAGChunkAndSrc,
    RAGQueryResult,
    RAGSearchResult,
    RAGUpsertResult,
)
from main import app


def test_rag_models_valid() -> None:
    chunk = RAGChunkAndSrc(chunks=["chunk 1", "chunk 2"], source_id="guide.pdf")
    assert len(chunk.chunks) == 2

    upsert = RAGUpsertResult(ingested=2)
    assert upsert.ingested == 2

    search = RAGSearchResult(contexts=["ctx"], sources=["guide.pdf"])
    assert search.sources == ["guide.pdf"]

    result = RAGQueryResult(
        answer="Casque et lunettes obligatoires.",
        sources=["guide.pdf"],
        num_contexts=1,
        pii_redactions=0,
        requires_human_review=False,
        review_reasons=[],
    )
    assert result.requires_human_review is False


def test_rag_query_result_rejects_invalid_types() -> None:
    with pytest.raises(ValidationError):
        RAGQueryResult(
            answer="ok",
            sources=["guide.pdf"],
            num_contexts="not-an-int",  # type: ignore[arg-type]
        )


def test_root_and_health_endpoints() -> None:
    client = TestClient(app)
    root = client.get("/")
    assert root.status_code == 200
    assert "Hello World" in root.json()["message"]

    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "company": "BâtiPro Construction Inc.",
    }
