import datetime
import logging
import os
import uuid

import inngest
import inngest.fast_api
from dotenv import load_dotenv
from fastapi import FastAPI
from google.genai import types

from custom_types import (
    RAGChunkAndSrc,
    RAGQueryResult,
    RAGSearchResult,
    RAGUpsertResult,
)
from data_loader import embed_texts, get_gemini_client, load_and_chunk_pdf
from vector_db import QdrantStorage

load_dotenv()

CHAT_MODEL = os.getenv("GEMINI_CHAT_MODEL", "gemini-2.5-flash")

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
async def rag_ingest_pdf(ctx: inngest.Context) -> dict:
    """Ingest a PDF document: chunk text, embed with Gemini, and upsert into Qdrant."""

    def _load(ctx: inngest.Context) -> RAGChunkAndSrc:
        pdf_path = ctx.event.data["pdf_path"]
        source_id = ctx.event.data.get("source_id", os.path.basename(pdf_path))
        chunks = load_and_chunk_pdf(pdf_path)
        return RAGChunkAndSrc(chunks=chunks, source_id=source_id)

    def _upsert(chunks_and_src: RAGChunkAndSrc) -> RAGUpsertResult:
        chunks = chunks_and_src.chunks
        source_id = chunks_and_src.source_id
        if not chunks:
            return RAGUpsertResult(ingested=0)

        vectors = embed_texts(chunks)
        ids = [
            str(uuid.uuid5(uuid.NAMESPACE_URL, f"{source_id}:{i}"))
            for i in range(len(chunks))
        ]
        payloads = [
            {"source": source_id, "text": chunks[i]}
            for i in range(len(chunks))
        ]
        QdrantStorage().upsert(ids, vectors, payloads)
        return RAGUpsertResult(ingested=len(chunks))

    chunks_and_src = await ctx.step.run(
        "load-and-chunk",
        lambda: _load(ctx),
        output_type=RAGChunkAndSrc,
    )
    ingested = await ctx.step.run(
        "embed-and-upsert",
        lambda: _upsert(chunks_and_src),
        output_type=RAGUpsertResult,
    )
    return ingested.model_dump()


@inngest_client.create_function(
    fn_id="RAG: Query Construction AI",
    trigger=inngest.TriggerEvent(event="rag/query_pdf_ai"),
)
async def rag_query_pdf_ai(ctx: inngest.Context) -> dict:
    """Answer a user question using vector search in Qdrant and Gemini."""

    def _search(question: str, top_k: int = 5) -> RAGSearchResult:
        query_vec = embed_texts([question])[0]
        found = QdrantStorage().search(query_vec, top_k=top_k)
        return RAGSearchResult(
            contexts=found["contexts"],
            sources=found["sources"],
        )

    def _generate_answer(question: str, contexts: list[str]) -> str:
        context_block = "\n\n".join(f"- {c}" for c in contexts)
        user_content = (
            "Utilise uniquement le contexte ci-dessous provenant des documents internes "
            "de BâtiPro Construction Inc. pour répondre à la question.\n\n"
            f"Contexte:\n{context_block}\n\n"
            f"Question: {question}\n"
            "Réponds de façon claire, précise et structurée dans la langue de la question. "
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
        return (response.text or "").strip()

    question = ctx.event.data["question"]
    top_k = int(ctx.event.data.get("top_k", 5))

    found = await ctx.step.run(
        "embed-and-search",
        lambda: _search(question, top_k),
        output_type=RAGSearchResult,
    )

    answer = await ctx.step.run(
        "generate-llm-answer",
        lambda: _generate_answer(question, found.contexts),
    )

    result = RAGQueryResult(
        answer=answer,
        sources=found.sources,
        num_contexts=len(found.contexts),
    )
    return result.model_dump()


app = FastAPI(title="BâtiPro Construction — RAG AI API")


@app.get("/health")
def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok", "company": "BâtiPro Construction Inc."}


inngest.fast_api.serve(
    app,
    inngest_client,
    [rag_ingest_pdf, rag_query_pdf_ai],
)
