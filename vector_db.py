import os
from collections import Counter
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchAny,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from data_loader import EMBED_DIM


class QdrantStorage:
    """Wrapper around QdrantClient for storing, filtering, and managing document chunks."""

    def __init__(
        self,
        url: str | None = None,
        collection: str | None = None,
        dim: int = EMBED_DIM,
        api_key: str | None = None,
    ) -> None:
        resolved_url = url or os.getenv("QDRANT_URL", "http://localhost:6333")
        resolved_collection = collection or os.getenv("QDRANT_COLLECTION", "batipro_docs")
        resolved_api_key = (
            api_key if api_key is not None else os.getenv("QDRANT_API_KEY", "").strip()
        ) or None
        self.client = QdrantClient(
            url=resolved_url,
            api_key=resolved_api_key,
            timeout=30,
        )
        self.collection = resolved_collection
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )
            self.client.create_payload_index(
                collection_name=self.collection,
                field_name="source",
                field_schema=PayloadSchemaType.KEYWORD,
            )

    def upsert(
        self,
        ids: list[str],
        vectors: list[list[float]],
        payloads: list[dict[str, Any]],
    ) -> None:
        """Insert or update vectors and metadata payloads in Qdrant."""
        points = [
            PointStruct(id=ids[i], vector=vectors[i], payload=payloads[i])
            for i in range(len(ids))
        ]
        self.client.upsert(collection_name=self.collection, points=points)

    def search(
        self,
        query_vector: list[float],
        top_k: int = 5,
        source_filter: list[str] | None = None,
    ) -> dict[str, Any]:
        """Search Qdrant for the top-k most similar chunks with optional source filter."""
        query_filter = None
        if source_filter:
            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="source",
                        match=MatchAny(any=source_filter),
                    )
                ]
            )

        results = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            query_filter=query_filter,
            with_payload=True,
            limit=top_k,
        ).points

        contexts: list[str] = []
        sources: set[str] = set()
        citations: list[dict[str, str | None]] = []
        seen_citations: set[tuple[str, str | None]] = set()

        for hit in results:
            payload = getattr(hit, "payload", None) or {}
            text = payload.get("text", "")
            source = payload.get("source", "")
            page_label = payload.get("page_label")
            if text:
                prefix = f"[{source} — p. {page_label}] " if source and page_label else ""
                contexts.append(f"{prefix}{text}")
            if source:
                sources.add(source)
                key = (source, str(page_label) if page_label is not None else None)
                if key not in seen_citations:
                    seen_citations.add(key)
                    citations.append({"source": key[0], "page_label": key[1]})

        return {
            "contexts": contexts,
            "sources": sorted(sources),
            "citations": citations,
        }

    def list_documents(self) -> list[dict[str, Any]]:
        """List all indexed documents and their chunk counts."""
        counts: Counter[str] = Counter()
        next_offset = None

        while True:
            points, next_offset = self.client.scroll(
                collection_name=self.collection,
                limit=256,
                offset=next_offset,
                with_payload=["source"],
                with_vectors=False,
            )
            for point in points:
                payload = getattr(point, "payload", None) or {}
                source = payload.get("source")
                if source:
                    counts[str(source)] += 1
            if next_offset is None:
                break

        return [
            {"source_id": source_id, "chunk_count": count}
            for source_id, count in sorted(counts.items())
        ]

    def delete_document(self, source_id: str) -> int:
        """Delete all chunks belonging to a given source_id and return deleted count."""
        doc_filter = Filter(
            must=[
                FieldCondition(
                    key="source",
                    match=MatchValue(value=source_id),
                )
            ]
        )
        before = self.client.count(
            collection_name=self.collection,
            count_filter=doc_filter,
            exact=True,
        ).count
        if before > 0:
            self.client.delete(
                collection_name=self.collection,
                points_selector=FilterSelector(filter=doc_filter),
                wait=True,
            )
        return int(before)
