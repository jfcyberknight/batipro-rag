import datetime
import logging
import os
import tempfile
import uuid
from pathlib import Path
from typing import Annotated, Any

import inngest
import inngest.fast_api
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from google.genai import types

from audit_db import estimate_gemini_cost_usd, get_audit_store
from custom_types import (
    Citation,
    DocumentInfo,
    RAGChunkAndSrc,
    RAGQueryRequest,
    RAGQueryResult,
    RAGSearchResult,
    RAGUpsertResult,
    ReviewUpdateRequest,
)
from data_loader import (
    embed_texts,
    get_gemini_client,
    load_and_chunk_pdf_with_pages,
)
from guardrails import evaluate_human_review
from pii import mask_pii
from vector_db import QdrantStorage

load_dotenv()

CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
SAMPLE_PDF_DIR = Path("data/sample_pdfs")


def build_chunk_id(source_id: str, chunk_index: int) -> str:
    """Return a deterministic UUIDv5 chunk identifier for idempotent Qdrant upserts."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source_id}:{chunk_index}"))


def get_vector_storage() -> QdrantStorage:
    """Return a QdrantStorage instance (separated for testability)."""
    return QdrantStorage()


def _upsert_chunks(chunks_and_src: RAGChunkAndSrc) -> RAGUpsertResult:
    chunks = chunks_and_src.chunks
    source_id = chunks_and_src.source_id
    page_labels = chunks_and_src.page_labels
    if not chunks:
        return RAGUpsertResult(ingested=0, source_id=source_id)

    sanitized_chunks = [mask_pii(chunk).masked_text for chunk in chunks]
    vectors = embed_texts(sanitized_chunks)
    ids = [build_chunk_id(source_id, i) for i in range(len(sanitized_chunks))]
    payloads = [
        {
            "source": source_id,
            "text": sanitized_chunks[i],
            "page_label": page_labels[i] if i < len(page_labels) else None,
        }
        for i in range(len(sanitized_chunks))
    ]
    get_vector_storage().upsert(ids, vectors, payloads)
    return RAGUpsertResult(ingested=len(sanitized_chunks), source_id=source_id)


def _search_contexts(
    question: str,
    top_k: int = 5,
    source_filter: list[str] | None = None,
) -> RAGSearchResult:
    query_vec = embed_texts([question])[0]
    found = get_vector_storage().search(
        query_vec,
        top_k=top_k,
        source_filter=source_filter,
    )
    citations = [Citation(**c) for c in found.get("citations", [])]
    return RAGSearchResult(
        contexts=found["contexts"],
        sources=found["sources"],
        citations=citations,
    )


def _generate_answer_with_usage(
    question: str,
    contexts: list[str],
) -> dict[str, Any]:
    context_block = "\n\n".join(f"- {c}" for c in contexts)
    user_content = (
        "Utilise uniquement le contexte ci-dessous provenant des documents internes "
        "de BâtiPro Construction Inc. pour répondre à la question.\n\n"
        f"Contexte:\n{context_block}\n\n"
        f"Question: {question}\n"
        "Réponds de façon claire, précise et structurée dans la langue de la question. "
        "Cite les sources et numéros de page lorsque disponibles. "
        "Si l'information n'est pas dans le contexte, indique-le clairement."
    )
    client = get_gemini_client()
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=user_content,
        config=types.GenerateContentConfig(
            system_instruction=(
                "Tu es l'assistant documentaire IA de BâtiPro Construction Inc. "
                "Tu aides les ingénieurs, chargés de projet et chefs de chantier "
                "à consulter les devis, guides de sécurité et manuels qualité."
            ),
            temperature=0.2,
            max_output_tokens=1024,
        ),
    )
    usage = getattr(response, "usage_metadata", None)
    input_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
    output_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
    return {
        "answer": (response.text or "").strip(),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": estimate_gemini_cost_usd(
            CHAT_MODEL,
            input_tokens,
            output_tokens,
        ),
    }


def ingest_pdf_sync(pdf_path: str, source_id: str | None = None) -> RAGUpsertResult:
    """Load, chunk with page labels, mask PII, embed, and upsert a PDF into Qdrant."""
    resolved_source = source_id or os.path.basename(pdf_path)
    doc_chunks = load_and_chunk_pdf_with_pages(pdf_path)
    payload = RAGChunkAndSrc(
        chunks=[c.text for c in doc_chunks],
        source_id=resolved_source,
        page_labels=[c.page_label for c in doc_chunks],
    )
    return _upsert_chunks(payload)


def query_rag_sync(
    question: str,
    *,
    top_k: int = 5,
    source_filter: list[str] | None = None,
    estimated_amount_cad: float | None = None,
) -> RAGQueryResult:
    """Run the complete RAG + Loi 25 pipeline synchronously and record an audit entry."""
    sanitized = mask_pii(question)
    found = _search_contexts(
        sanitized.masked_text,
        top_k=top_k,
        source_filter=source_filter,
    )
    gen = _generate_answer_with_usage(sanitized.masked_text, found.contexts)
    review = evaluate_human_review(
        question,
        num_contexts=len(found.contexts),
        estimated_amount_cad=estimated_amount_cad,
        redactions=sanitized.redactions,
    )
    review_status = (
        "pending_human_review" if review.requires_human_review else "auto_approved"
    )
    query_id = str(uuid.uuid4())
    get_audit_store().record_query(
        {
            "id": query_id,
            "sanitized_question": sanitized.masked_text,
            "answer": gen["answer"],
            "sources": found.sources,
            "citations": [c.model_dump() for c in found.citations],
            "num_contexts": len(found.contexts),
            "pii_redactions": sanitized.redactions,
            "estimated_amount_cad": estimated_amount_cad,
            "requires_human_review": review.requires_human_review,
            "review_reasons": review.reasons,
            "review_status": review_status,
            "llm_model": CHAT_MODEL,
            "input_tokens": gen["input_tokens"],
            "output_tokens": gen["output_tokens"],
            "estimated_cost_usd": gen["estimated_cost_usd"],
        }
    )
    return RAGQueryResult(
        query_id=query_id,
        answer=gen["answer"],
        sources=found.sources,
        citations=found.citations,
        num_contexts=len(found.contexts),
        pii_redactions=sanitized.redactions,
        requires_human_review=review.requires_human_review,
        review_reasons=review.reasons,
        review_status=review_status,
        input_tokens=gen["input_tokens"],
        output_tokens=gen["output_tokens"],
        estimated_cost_usd=gen["estimated_cost_usd"],
    )


inngest_client = inngest.Inngest(
    app_id="batipro_rag_app",
    logger=logging.getLogger("uvicorn"),
    is_production=False,
    serializer=inngest.PydanticSerializer(),
)


@inngest_client.create_function(
    fn_id="RAG: Ingest Construction PDF",
    trigger=inngest.TriggerEvent(event="rag/ingest_pdf"),
    throttle=inngest.Throttle(
        limit=5,
        period=datetime.timedelta(minutes=1),
    ),
    rate_limit=inngest.RateLimit(
        limit=10,
        period=datetime.timedelta(hours=1),
        key="event.data.source_id",
    ),
)
async def rag_ingest_pdf(ctx: inngest.Context) -> dict[str, Any]:
    """Ingest a PDF document: chunk text with pages, embed with Gemini, and upsert into Qdrant."""

    def _load(ctx: inngest.Context) -> RAGChunkAndSrc:
        pdf_path = ctx.event.data["pdf_path"]
        source_id = ctx.event.data.get("source_id", os.path.basename(pdf_path))
        doc_chunks = load_and_chunk_pdf_with_pages(pdf_path)
        return RAGChunkAndSrc(
            chunks=[c.text for c in doc_chunks],
            source_id=source_id,
            page_labels=[c.page_label for c in doc_chunks],
        )

    chunks_and_src = await ctx.step.run(
        "load-and-chunk",
        lambda: _load(ctx),
        output_type=RAGChunkAndSrc,
    )
    ingested = await ctx.step.run(
        "embed-and-upsert",
        lambda: _upsert_chunks(chunks_and_src),
        output_type=RAGUpsertResult,
    )
    return ingested.model_dump()


@inngest_client.create_function(
    fn_id="RAG: Query Construction AI",
    trigger=inngest.TriggerEvent(event="rag/query_pdf_ai"),
)
async def rag_query_pdf_ai(ctx: inngest.Context) -> dict[str, Any]:
    """Answer a user question using vector search in Qdrant, Gemini, and Loi 25 guardrails."""
    question = ctx.event.data["question"]
    top_k = int(ctx.event.data.get("top_k", 5))
    source_filter = ctx.event.data.get("source_filter")
    raw_amount = ctx.event.data.get("estimated_amount_cad")
    estimated_amount_cad = float(raw_amount) if raw_amount is not None else None
    sanitized_question = mask_pii(question)

    found = await ctx.step.run(
        "embed-and-search",
        lambda: _search_contexts(
            sanitized_question.masked_text,
            top_k=top_k,
            source_filter=source_filter,
        ),
        output_type=RAGSearchResult,
    )

    gen = await ctx.step.run(
        "generate-llm-answer",
        lambda: _generate_answer_with_usage(
            sanitized_question.masked_text,
            found.contexts,
        ),
    )

    review = evaluate_human_review(
        question,
        num_contexts=len(found.contexts),
        estimated_amount_cad=estimated_amount_cad,
        redactions=sanitized_question.redactions,
    )
    review_status = (
        "pending_human_review" if review.requires_human_review else "auto_approved"
    )
    query_id = str(uuid.uuid4())
    get_audit_store().record_query(
        {
            "id": query_id,
            "sanitized_question": sanitized_question.masked_text,
            "answer": gen["answer"],
            "sources": found.sources,
            "citations": [c.model_dump() for c in found.citations],
            "num_contexts": len(found.contexts),
            "pii_redactions": sanitized_question.redactions,
            "estimated_amount_cad": estimated_amount_cad,
            "requires_human_review": review.requires_human_review,
            "review_reasons": review.reasons,
            "review_status": review_status,
            "llm_model": CHAT_MODEL,
            "input_tokens": gen["input_tokens"],
            "output_tokens": gen["output_tokens"],
            "estimated_cost_usd": gen["estimated_cost_usd"],
        }
    )

    result = RAGQueryResult(
        query_id=query_id,
        answer=gen["answer"],
        sources=found.sources,
        citations=found.citations,
        num_contexts=len(found.contexts),
        pii_redactions=sanitized_question.redactions,
        requires_human_review=review.requires_human_review,
        review_reasons=review.reasons,
        review_status=review_status,
        input_tokens=gen["input_tokens"],
        output_tokens=gen["output_tokens"],
        estimated_cost_usd=gen["estimated_cost_usd"],
    )
    return result.model_dump()


app = FastAPI(title="BâtiPro Construction — RAG AI API")


@app.get("/")
def root() -> dict[str, str]:
    """Hello World root endpoint for instant deployment verification."""
    return {
        "message": "Hello World — BâtiPro Construction Inc. RAG AI API",
        "status": "ok",
        "health": "/health",
        "docs": "/docs",
    }


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "company": "BâtiPro Construction Inc."}


@app.post("/api/ingest", response_model=RAGUpsertResult)
async def api_ingest_pdf(
    file: Annotated[UploadFile | None, File()] = None,
    sample_name: Annotated[str | None, Query()] = None,
) -> RAGUpsertResult:
    """Ingest an uploaded PDF or a bundled sample PDF directly via REST."""
    if sample_name:
        safe_name = Path(sample_name).name
        candidate = SAMPLE_PDF_DIR / safe_name
        if not candidate.exists():
            raise HTTPException(status_code=404, detail=f"Sample PDF not found: {safe_name}")
        return ingest_pdf_sync(str(candidate), source_id=safe_name)

    if file is None or not file.filename:
        raise HTTPException(status_code=400, detail="Provide a PDF file or sample_name.")

    safe_name = Path(file.filename).name
    content = await file.read()
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(content)
        tmp_path = tmp.name
    try:
        return ingest_pdf_sync(tmp_path, source_id=safe_name)
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.post("/api/query", response_model=RAGQueryResult)
def api_query_rag(payload: RAGQueryRequest) -> RAGQueryResult:
    """Query the RAG assistant directly via REST."""
    return query_rag_sync(
        payload.question,
        top_k=payload.top_k,
        source_filter=payload.source_filter,
        estimated_amount_cad=payload.estimated_amount_cad,
    )


@app.get("/api/documents", response_model=list[DocumentInfo])
def api_list_documents() -> list[DocumentInfo]:
    """List all PDF documents currently indexed in Qdrant."""
    docs = get_vector_storage().list_documents()
    return [DocumentInfo(**doc) for doc in docs]


@app.delete("/api/documents/{source_id:path}")
def api_delete_document(source_id: str) -> dict[str, Any]:
    """Delete all chunks for a given PDF document from Qdrant."""
    deleted = get_vector_storage().delete_document(source_id)
    if deleted == 0:
        raise HTTPException(status_code=404, detail=f"Document not found: {source_id}")
    return {"source_id": source_id, "deleted_chunks": deleted}


@app.get("/api/reviews")
def api_list_reviews(
    status: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[dict[str, Any]]:
    """List Loi 25 audit log entries and human-review items."""
    return get_audit_store().list_reviews(status=status, limit=limit)


@app.patch("/api/reviews/{query_id}")
def api_update_review(
    query_id: str,
    payload: ReviewUpdateRequest,
) -> dict[str, Any]:
    """Approve or reject a flagged RAG response."""
    updated = get_audit_store().update_review_status(
        query_id,
        status=payload.status,
        reviewer_note=payload.reviewer_note,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Review entry not found: {query_id}")
    return updated


inngest.fast_api.serve(
    app,
    inngest_client,
    [rag_ingest_pdf, rag_query_pdf_ai],
)
