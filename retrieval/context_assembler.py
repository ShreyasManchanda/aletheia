import logging
import re

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 4000
DEMO_MAX_TOKENS = 2000
CHARS_PER_TOKEN_ESTIMATE = 4


def clean_excerpt(text: str, max_chars: int | None = None) -> str:
    """Make mid-overlap chunk text readable for UI and LLM context."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n").strip()
    if not cleaned:
        return ""

    if cleaned[0].islower():
        match = re.search(r"(?:^|[\n.!?])\s*([A-Z\[\*].*)", cleaned, re.S)
        if match:
            cleaned = match.group(1).strip()
        else:
            cleaned = "…" + cleaned.lstrip()

    if max_chars is not None and len(cleaned) > max_chars:
        cut = cleaned[: max_chars - 1]
        sp = cut.rfind(" ")
        if sp > max_chars // 2:
            cut = cut[:sp]
        cleaned = cut.rstrip(" ,;:") + "…"
    return cleaned


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return len(text) // CHARS_PER_TOKEN_ESTIMATE


def get_chunk_score(chunk: dict) -> float:
    score = chunk.get("final_score")
    if score is None:
        score = chunk.get("rerank_score")
        if score is None:
            score = chunk.get("hybrid_score")
            if score is None:
                score = chunk.get("score", 0)
    return score


def assemble_context(
    chunks: list[dict],
    max_tokens: int = DEFAULT_MAX_TOKENS,
    demo_mode: bool = False,
) -> tuple[str, list[dict]]:
    if not chunks:
        return "No relevant documents found.", []
    
    effective_max_tokens = DEMO_MAX_TOKENS if demo_mode else max_tokens
    
    seen_chunk_ids: set[str] = set()
    unique_chunks: list[dict] = []
    
    for chunk in chunks:
        chunk_id = chunk.get("chunk_id")
        if chunk_id and chunk_id not in seen_chunk_ids:
            seen_chunk_ids.add(chunk_id)
            unique_chunks.append(chunk)
    
    sorted_chunks = sorted(
        unique_chunks,
        key=lambda c: (-get_chunk_score(c), c.get("chunk_id", "")),
    )
    
    total_tokens = 0
    selected_chunks: list[dict] = []
    context_parts: list[str] = []
    
    for chunk in sorted_chunks:
        text = clean_excerpt(chunk.get("text", ""))
        if not text:
            continue
        chunk = {**chunk, "text": text}
        
        chunk_tokens = estimate_tokens(text)
        
        if total_tokens + chunk_tokens > effective_max_tokens and selected_chunks:
            break
        
        selected_chunks.append(chunk)
        total_tokens += chunk_tokens
        
        source = chunk.get("source", "unknown")
        scope_name = chunk.get("source_scope_name", chunk.get("source_scope", "unknown"))
        chunk_index = chunk.get("chunk_index", 0)
        score = get_chunk_score(chunk)
        
        part = f"[{len(selected_chunks)}] Source: {source} / {scope_name} (relevance: {score:.2f}, chunk: {chunk_index})\n{text}\n"
        context_parts.append(part)
    
    if not context_parts:
        return "No relevant documents found.", []
    
    full_context = "\n".join(context_parts)
    
    sources = []
    for chunk in selected_chunks:
        created_at = chunk.get("created_at")
        if hasattr(created_at, "isoformat"):
            created_at = created_at.isoformat()

        sources.append({
            "chunk_id": chunk.get("chunk_id", "unknown"),
            "source": chunk.get("source", "unknown"),
            "source_doc_id": chunk.get("source_doc_id", "unknown"),
            "source_scope": chunk.get("source_scope"),
            "source_scope_name": chunk.get("source_scope_name", chunk.get("source_scope", "unknown")),
            "score": get_chunk_score(chunk),
            "text": chunk.get("text", ""),
            "chunk_index": chunk.get("chunk_index", 0),
            "author_email": chunk.get("author_email"),
            "graph_expanded": chunk.get("graph_expanded", False),
            "created_at": created_at,
        })
    
    logger.debug(f"Context assembled: {len(sources)} chunks, ~{total_tokens} tokens, demo_mode={demo_mode}")
    
    return full_context, sources


def format_sources_for_citation(sources: list[dict]) -> list[dict]:
    formatted = []
    
    for source in sources:
        scope_name = source.get("source_scope_name")
        if not scope_name:
            scope = source.get("source_scope", "")
            if scope.startswith("C"):
                scope_name = "#" + scope[1:].lower()
            else:
                scope_name = scope
        
        formatted.append({
            "chunk_id": source.get("chunk_id", "unknown"),
            "source": source.get("source"),
            "scope_name": scope_name,
            "score": round(source.get("score", 0), 3),
            "author_email": source.get("author_email"),
        })
    
    return formatted
