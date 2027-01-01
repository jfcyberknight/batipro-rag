from pydantic import BaseModel, Field


class RAGChunkAndSrc(BaseModel):
    """Result of loading and chunking a PDF document."""

    chunks: list[str]
    source_id: str


class RAGUpsertResult(BaseModel):
    """Result of upserting embedded chunks into Qdrant."""

    ingested: int


class RAGSearchResult(BaseModel):
    """Result of searching Qdrant for relevant document contexts."""

    contexts: list[str]
    sources: list[str]


class RAGQueryResult(BaseModel):
    """Final RAG answer returned to the user."""

    answer: str
    sources: list[str]
    num_contexts: int
    pii_redactions: int = 0
    requires_human_review: bool = False
    review_reasons: list[str] = Field(default_factory=list)
