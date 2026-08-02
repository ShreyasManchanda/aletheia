import logging
import os

from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams, PointStruct, Filter

from shared.types import NormalizedChunk
from shared.embeddings import embed_text, VECTOR_SIZE

logger = logging.getLogger(__name__)


COLLECTION_NAME = os.environ.get("QDRANT_COLLECTION", "aletheia_chunks")
DISTANCE = Distance.COSINE


class AletheiaQdrant:
    def __init__(self, location: str | None = None):
        if location is None:
            location = os.environ.get("QDRANT_URL", "http://localhost:6333")
        # check_compatibility=False: compose pins server 1.13.x; client may be newer
        try:
            self.client = QdrantClient(url=location, check_compatibility=False)
        except TypeError:
            self.client = QdrantClient(url=location)
    
    def ensure_collection(self) -> bool:
        try:
            collections = self.client.get_collections().collections
            names = [c.name for c in collections]
            if COLLECTION_NAME not in names:
                self.client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(
                        size=VECTOR_SIZE,
                        distance=DISTANCE,
                    ),
                )
                return True
            return True
        except Exception as e:
            logger.error(f"Error ensuring collection: {e}")
            return False
    
    def embed(self, text: str) -> list[float]:
        return embed_text(text)
    
    def upsert_chunk(self, chunk: NormalizedChunk) -> str:
        embedding = self.embed(chunk.text)
        
        first_150 = chunk.text[:150] if len(chunk.text) > 150 else chunk.text
        
        payload = {
            "chunk_id": chunk.chunk_id,
            "source": chunk.source,
            "source_doc_id": chunk.source_doc_id,
            "source_native_id": chunk.source_native_id,
            "chunk_index": chunk.chunk_index,
            "source_scope": chunk.source_scope,
            "source_scope_name": chunk.source_scope_name,
            "created_at": chunk.created_at.isoformat(),
            "mentioned_ticket_ids": chunk.mentioned_ticket_ids,
            "mentioned_issue_refs": chunk.mentioned_issue_refs,
            "superseded": chunk.superseded,
            "version": chunk.version,
            "author_email": chunk.author_email,
            "entities": [e.normalized_name for e in chunk.entities],
            "text": chunk.text,
            "first_150_chars": first_150,
        }
        
        point = PointStruct(
            id=chunk.chunk_id,
            vector=embedding,
            payload=payload,
        )
        
        self.client.upsert(
            collection_name=COLLECTION_NAME,
            points=[point],
        )
        
        return chunk.chunk_id
    
    def upsert_chunks(self, chunks: list[NormalizedChunk]) -> list[str]:
        return [self.upsert_chunk(c) for c in chunks]
    
    def search(self, query: str, top_k: int = 5, scope_filter: Filter | None = None) -> list[dict]:
        embedding = self.embed(query)
        
        results = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=embedding,
            limit=top_k,
            query_filter=scope_filter,
        )
        
        return [
            {
                "chunk_id": r.id,
                "score": r.score,
                "source": r.payload.get("source"),
                "source_doc_id": r.payload.get("source_doc_id"),
                "source_native_id": r.payload.get("source_native_id"),
                "chunk_index": r.payload.get("chunk_index", 0),
                "source_scope": r.payload.get("source_scope"),
                "text": r.payload.get("text", r.payload.get("first_150_chars", "")),
                "source_scope_name": r.payload.get("source_scope_name"),
                "author_email": r.payload.get("author_email"),
            }
            for r in results.points
        ]
    
    def health_check(self) -> bool:
        try:
            self.client.get_collections()
            return True
        except Exception:
            return False
    
    def retrieve_chunk(self, chunk_id: str) -> dict | None:
        try:
            results = self.client.retrieve(
                collection_name=COLLECTION_NAME,
                ids=[chunk_id],
                with_payload=True,
                with_vectors=False,
            )
            if results:
                point = results[0]
                return {
                    "chunk_id": point.id,
                    "source": point.payload.get("source"),
                    "source_doc_id": point.payload.get("source_doc_id"),
                    "source_native_id": point.payload.get("source_native_id"),
                    "source_scope": point.payload.get("source_scope"),
                    "source_scope_name": point.payload.get("source_scope_name"),
                    "created_at": point.payload.get("created_at"),
                    "author_email": point.payload.get("author_email"),
                    "entities": point.payload.get("entities", []),
                    "mentioned_ticket_ids": point.payload.get("mentioned_ticket_ids", []),
                    "mentioned_issue_refs": point.payload.get("mentioned_issue_refs", []),
                    "first_150_chars": point.payload.get("first_150_chars", ""),
                    "text": point.payload.get("text", ""),
                }
            return None
        except Exception as e:
            logger.error(f"Failed to retrieve chunk {chunk_id}: {e}")
            return None


_qdrant_instance: AletheiaQdrant | None = None


def get_qdrant() -> AletheiaQdrant:
    global _qdrant_instance
    if _qdrant_instance is None:
        url = os.environ.get("QDRANT_URL", "http://localhost:6333")
        _qdrant_instance = AletheiaQdrant(location=url)
        _qdrant_instance.ensure_collection()
    return _qdrant_instance
