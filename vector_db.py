import os

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from data_loader import EMBED_DIM


class QdrantStorage:
    """Wrapper around QdrantClient for storing and querying document chunks."""

    def __init__(
        self,
        url: str | None = None,
        collection: str | None = None,
        dim: int = EMBED_DIM,
    ) -> None:
        resolved_url = url or os.getenv("QDRANT_URL", "http://localhost:6333")
        resolved_collection = collection or os.getenv("QDRANT_COLLECTION", "batipro_docs")
        self.client = QdrantClient(url=resolved_url, timeout=30)
        self.collection = resolved_collection
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )

    def upsert(
        self,
        ids: list[str],
        vectors: list[list[float]],
        payloads: list[dict],
    ) -> None:
        """Insert or update vectors and metadata payloads in Qdrant."""
        points = [
            PointStruct(id=ids[i], vector=vectors[i], payload=payloads[i])
            for i in range(len(ids))
        ]
        self.client.upsert(collection_name=self.collection, points=points)

    def search(self, query_vector: list[float], top_k: int = 5) -> dict:
        """Search Qdrant for the top-k most similar chunks."""
        results = self.client.query_points(
            collection_name=self.collection,
            query=query_vector,
            with_payload=True,
            limit=top_k,
        ).points

        contexts: list[str] = []
        sources: set[str] = set()

        for hit in results:
            payload = getattr(hit, "payload", None) or {}
            text = payload.get("text", "")
            source = payload.get("source", "")
            if text:
                contexts.append(text)
            if source:
                sources.add(source)

        return {"contexts": contexts, "sources": sorted(sources)}
