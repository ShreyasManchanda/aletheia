from typing import Iterator

from shared.types import NormalizedChunk
from shared.embeddings import embed_text, cosine_similarity


MAX_TOKENS = 512
OVERLAP_RATIO = 0.15
SLACK_SEMANTIC_SPLIT_THRESHOLD = 0.4


def estimate_tokens(text: str) -> int:
    return len(text) // 4


def split_text(text: str, max_tokens: int = MAX_TOKENS, overlap_ratio: float = OVERLAP_RATIO) -> list[str]:
    if estimate_tokens(text) <= max_tokens:
        return [text]
    
    chars_per_chunk = max_tokens * 4
    overlap_chars = int(chars_per_chunk * overlap_ratio)
    
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chars_per_chunk, len(text))
        chunks.append(text[start:end])
        start = end - overlap_chars
        if start >= len(text) - overlap_chars:
            break
    
    return chunks


def chunk(doc: NormalizedChunk) -> list[NormalizedChunk]:
    if doc.source == "slack":
        doc_type = doc.metadata.get("doc_type", "session")
        if doc_type == "bot":
            return _chunk_bot(doc)
        elif doc_type == "thread":
            return _chunk_thread(doc)
        else:
            return _chunk_session(doc)
    
    text_chunks = split_text(doc.text)
    if len(text_chunks) == 1:
        return [doc]
    
    return _split_chunk(doc, text_chunks)


def _split_chunk(doc: NormalizedChunk, text_chunks: list[str]) -> list[NormalizedChunk]:
    import hashlib
    from uuid import NAMESPACE_DNS, uuid5
    
    chunks = []
    for i, text in enumerate(text_chunks):
        text_hash = hashlib.sha256(text.encode()).hexdigest()
        chunk_id = str(uuid5(NAMESPACE_DNS, f"{doc.source}:{doc.source_native_id}:{i}:{text_hash}"))
        
        new_chunk = NormalizedChunk(
            chunk_id=chunk_id,
            source=doc.source,
            source_doc_id=doc.source_doc_id,
            source_native_id=doc.source_native_id,
            chunk_index=i,
            version=doc.version,
            superseded=doc.superseded,
            text=text,
            text_hash=text_hash,
            author_email=doc.author_email,
            project_key=doc.project_key,
            created_at=doc.created_at,
            mentioned_ticket_ids=doc.mentioned_ticket_ids,
            mentioned_issue_refs=doc.mentioned_issue_refs,
            entities=doc.entities,
            source_scope=doc.source_scope,
            source_scope_name=doc.source_scope_name,
            metadata=doc.metadata,
            qdrant_id="",
        )
        chunks.append(new_chunk)
    
    return chunks


def _chunk_bot(doc: NormalizedChunk) -> list[NormalizedChunk]:
    return [doc]


def _chunk_thread(doc: NormalizedChunk) -> list[NormalizedChunk]:
    text_chunks = split_text(doc.text)
    if len(text_chunks) == 1:
        return [doc]
    return _split_chunk(doc, text_chunks)


def _chunk_session(doc: NormalizedChunk) -> list[NormalizedChunk]:
    text = doc.text
    lines = text.split("\n")
    
    if len(lines) <= 1:
        return [doc]
    
    message_embeddings = []
    non_empty_indices = []
    for idx, line in enumerate(lines):
        if line.strip():
            try:
                emb = embed_text(line)
                message_embeddings.append(emb)
                non_empty_indices.append(idx)
            except Exception:
                message_embeddings.append(None)
                non_empty_indices.append(idx)
    
    if len(message_embeddings) <= 1:
        return [doc]
    
    split_indices = []
    for i in range(1, len(message_embeddings)):
        prev_emb = message_embeddings[i - 1]
        curr_emb = message_embeddings[i]
        
        if prev_emb is None or curr_emb is None:
            continue
        
        try:
            sim = cosine_similarity(prev_emb, curr_emb)
            if sim < SLACK_SEMANTIC_SPLIT_THRESHOLD:
                split_indices.append(non_empty_indices[i])
        except Exception:
            continue
    
    if not split_indices:
        text_chunks = split_text(text)
        if len(text_chunks) == 1:
            return [doc]
        return _split_chunk(doc, text_chunks)
    
    sub_sessions = []
    prev_idx = 0
    for split_idx in split_indices:
        sub_sessions.append("\n".join(lines[prev_idx:split_idx]))
        prev_idx = split_idx
    sub_sessions.append("\n".join(lines[prev_idx:]))
    
    result = []
    chunk_index = 0
    
    for sub_text in sub_sessions:
        if not sub_text.strip():
            continue
        
        sub_chunks = split_text(sub_text)
        for sub_chunk_text in sub_chunks:
            import hashlib
            from uuid import NAMESPACE_DNS, uuid5
            
            text_hash = hashlib.sha256(sub_chunk_text.encode()).hexdigest()
            chunk_id = str(uuid5(NAMESPACE_DNS, f"{doc.source}:{doc.source_native_id}:{chunk_index}:{text_hash}"))
            
            new_chunk = NormalizedChunk(
                chunk_id=chunk_id,
                source=doc.source,
                source_doc_id=doc.source_doc_id,
                source_native_id=doc.source_native_id,
                chunk_index=chunk_index,
                version=doc.version,
                superseded=doc.superseded,
                text=sub_chunk_text,
                text_hash=text_hash,
                author_email=doc.author_email,
                project_key=doc.project_key,
                created_at=doc.created_at,
                mentioned_ticket_ids=doc.mentioned_ticket_ids,
                mentioned_issue_refs=doc.mentioned_issue_refs,
                entities=doc.entities,
                source_scope=doc.source_scope,
                source_scope_name=doc.source_scope_name,
                metadata=doc.metadata,
                qdrant_id="",
            )
            result.append(new_chunk)
            chunk_index += 1
    
    return result if result else [doc]


def chunk_batch(docs: Iterator[NormalizedChunk]) -> list[NormalizedChunk]:
    result = []
    for doc in docs:
        result.extend(chunk(doc))
    return result
