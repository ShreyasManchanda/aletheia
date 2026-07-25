import hashlib
from datetime import datetime
from typing import Iterator
from uuid import NAMESPACE_DNS, uuid5

from shared.types import EntityMention, NormalizedChunk, RawDocument


def normalize(raw: RawDocument) -> NormalizedChunk:
    text_hash = hashlib.sha256(raw.text.encode()).hexdigest()
    chunk_id = str(uuid5(NAMESPACE_DNS, f"{raw.source}:{raw.source_native_id}:0:{text_hash}"))
    created_at = raw.created_at
    if isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    
    return NormalizedChunk(
        chunk_id=chunk_id,
        source=raw.source,
        source_doc_id=raw.source_native_id,
        source_native_id=raw.source_native_id,
        chunk_index=0,
        version=1,
        superseded=False,
        text=raw.text,
        text_hash=text_hash,
        author_email=raw.author_email.lower(),
        project_key=raw.metadata.get("project_key", ""),
        created_at=created_at,
        mentioned_ticket_ids=raw.metadata.get("mentioned_ticket_ids", []),
        mentioned_issue_refs=raw.metadata.get("mentioned_issue_refs", []),
        entities=[],
        source_scope=raw.metadata.get("source_scope", raw.source_native_id),
        source_scope_name=raw.metadata.get("source_scope_name", raw.source_native_id),
        metadata=raw.metadata,
        qdrant_id="",
    )


def normalize_batch(raw_docs: Iterator[RawDocument]) -> list[NormalizedChunk]:
    return [normalize(raw) for raw in raw_docs]
