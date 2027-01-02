from typing import Literal

from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    """Single text chunk extracted from a PDF with optional page metadata."""

    text: str
    page_label: str | None = None


class Citation(BaseModel):
    """Source citation pointing to a PDF file and optional page label."""

    source: str
    page_label: str | None = None


class DocumentInfo(BaseModel):
    """Summary of an indexed document in Qdrant."""

    source_id: str
    chunk_count: int


class RAGChunkAndSrc(BaseModel):
    """Result of loading and chunking a PDF document."""

    chunks: list[str]
    source_id: str
    page_labels: list[str | None] = Field(default_factory=list)


class RAGUpsertResult(BaseModel):
    """Result of upserting embedded chunks into Qdrant."""

    ingested: int
    source_id: str = ""


class RAGSearchResult(BaseModel):
    """Result of searching Qdrant for relevant document contexts."""

    contexts: list[str]
    sources: list[str]
    citations: list[Citation] = Field(default_factory=list)


class RAGQueryRequest(BaseModel):
    """REST payload for querying the RAG assistant."""

    question: str = Field(min_length=2, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)
    source_filter: list[str] | None = None
    estimated_amount_cad: float | None = Field(default=None, ge=0)


class RAGQueryResult(BaseModel):
    """Final RAG answer returned to the user."""

    query_id: str = ""
    answer: str
    sources: list[str]
    citations: list[Citation] = Field(default_factory=list)
    num_contexts: int
    pii_redactions: int = 0
    requires_human_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    review_status: str = "auto_approved"
    input_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0


class ReviewUpdateRequest(BaseModel):
    """Human reviewer decision payload."""

    status: Literal["approved", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=1000)
