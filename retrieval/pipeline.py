import logging
from typing import Any
from dataclasses import dataclass, field

from retrieval.classifier import classify, ClassifiedQuery, QueryRoute
from retrieval.rbac import make_scope_filter
from retrieval.hybrid_search import hybrid_search
from retrieval.graph_expander import expand_with_graph
from retrieval.reranker import get_reranker
from retrieval.context_assembler import assemble_context, clean_excerpt
from events.reconstructor import reconstruct_event_timeline

logger = logging.getLogger(__name__)


def _chunk_lookup(*pools: list[dict]) -> dict[str, dict]:
    lookup: dict[str, dict] = {}
    for pool in pools:
        for chunk in pool:
            cid = chunk.get("chunk_id")
            if cid and cid not in lookup:
                lookup[str(cid)] = chunk
    return lookup


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def collapse_timeline_docs(timeline_docs: list[dict], max_rows: int = 12) -> list[dict]:
    """One row per source document; drop empty / duplicate Jira chunk spam."""
    if not timeline_docs:
        return []

    best: dict[str, dict] = {}
    order: list[str] = []

    def _quality(text: str) -> tuple[int, int]:
        t = text or ""
        starts_clean = 1 if t[:1].isupper() or t[:1] in "[*#…" else 0
        return (starts_clean, len(t))

    for doc in timeline_docs:
        text = clean_excerpt((doc.get("text") or "").strip(), max_chars=420)
        if not text:
            continue
        doc = {**doc, "text": text}
        key = str(
            doc.get("source_doc_id")
            or f"{doc.get('source')}:{doc.get('source_scope')}:{doc.get('chunk_id')}"
        )
        if key not in best:
            best[key] = doc
            order.append(key)
            continue
        if _quality(text) > _quality(best[key].get("text") or ""):
            prev = best[key]
            merged = {**doc}
            if prev.get("created_at") and (
                not doc.get("created_at") or str(prev["created_at"]) <= str(doc.get("created_at"))
            ):
                merged["created_at"] = prev["created_at"]
            best[key] = merged

    collapsed = [best[k] for k in order]
    collapsed.sort(key=lambda d: d.get("created_at") or "")
    return collapsed[:max_rows]


def enrich_timeline_docs(
    timeline_docs: list[dict],
    qdrant_client: Any,
    *pools: list[dict],
) -> list[dict]:
    """Attach text + citation fields so the UI can show excerpts and open details."""
    if not timeline_docs:
        return timeline_docs

    lookup = _chunk_lookup(*pools)

    for doc in timeline_docs:
        cid = doc.get("chunk_id")
        if not cid:
            continue
        hit = lookup.get(str(cid))
        if hit is None and qdrant_client is not None:
            try:
                hit = qdrant_client.retrieve_chunk(str(cid))
            except Exception as e:
                logger.debug(f"Timeline enrich retrieve failed for {cid}: {e}")
                hit = None
            if hit:
                lookup[str(cid)] = hit
        if not hit:
            continue

        text = (hit.get("text") or hit.get("first_150_chars") or "").strip()
        if text:
            doc["text"] = text
        scope_name = hit.get("source_scope_name") or hit.get("source_scope") or doc.get("source_scope")
        if scope_name:
            doc["source_scope_name"] = scope_name
        if hit.get("source_doc_id"):
            doc["source_doc_id"] = hit.get("source_doc_id")
        if hit.get("author_email") is not None:
            doc["author_email"] = hit.get("author_email")
        if hit.get("chunk_index") is not None:
            doc["chunk_index"] = hit.get("chunk_index")
        if not doc.get("created_at") and hit.get("created_at"):
            doc["created_at"] = hit.get("created_at")
        if not doc.get("source") and hit.get("source"):
            doc["source"] = hit.get("source")
        if not doc.get("source_scope") and hit.get("source_scope"):
            doc["source_scope"] = hit.get("source_scope")

    return timeline_docs


def merge_timeline_into_sources(
    sources: list[dict],
    timeline_docs: list[dict],
) -> list[dict]:
    """Ensure timeline rows are clickable citations even if rerank dropped them."""
    seen = {str(s.get("chunk_id")) for s in sources if s.get("chunk_id")}
    merged = list(sources)
    for doc in timeline_docs:
        cid = doc.get("chunk_id")
        if not cid or str(cid) in seen:
            continue
        text = (doc.get("text") or "").strip()
        if not text:
            continue
        merged.append({
            "chunk_id": str(cid),
            "source": doc.get("source", "unknown"),
            "source_doc_id": doc.get("source_doc_id") or str(cid),
            "source_scope": doc.get("source_scope"),
            "source_scope_name": doc.get("source_scope_name")
                or doc.get("source_scope")
                or "unknown",
            "score": float(doc.get("score") or 0),
            "text": text,
            "chunk_index": int(doc.get("chunk_index") or 0),
            "author_email": doc.get("author_email"),
            "graph_expanded": False,
            "created_at": _iso(doc.get("created_at")),
        })
        seen.add(str(cid))
    return merged


@dataclass
class PipelineResult:
    answer_context: str
    sources: list[dict]
    route: str
    entities: list[str] = field(default_factory=list)
    timeline: list[dict] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)


def run_retrieval_pipeline(
    query: str,
    permitted_scopes: list[str],
    qdrant_client: Any,
    neo4j_client: Any,
    top_k: int = 10,
    demo_mode: bool = False,
) -> PipelineResult:
    classified: ClassifiedQuery = classify(query)
    
    logger.info(f"Query classified as: {classified.route.value}, entities: {classified.entities[:5]}")
    
    scope_filter = make_scope_filter(permitted_scopes)
    
    hybrid_results = hybrid_search(
        query=query,
        qdrant_client=qdrant_client,
        scope_filter=scope_filter,
        top_k=top_k * 2,
    )
    
    if not hybrid_results:
        return PipelineResult(
            answer_context="No relevant documents found.",
            sources=[],
            route=classified.route.value,
            entities=classified.entities,
            metadata={"reason": "No hybrid search results"},
        )
    
    if classified.route == QueryRoute.EVENT:
        timeline_docs, expanded_results = reconstruct_event_timeline(
            neo4j_client=neo4j_client,
            event_entities=classified.entities,
            permitted_scopes=permitted_scopes,
            hybrid_results=hybrid_results,
        )
        expanded_results = expand_with_graph(
            hybrid_results=expanded_results,
            neo4j_client=neo4j_client,
            permitted_scopes=permitted_scopes,
            max_hops=2,
            is_event_query=True,
        )
    else:
        timeline_docs = []
        expanded_results = expand_with_graph(
            hybrid_results=hybrid_results,
            neo4j_client=neo4j_client,
            permitted_scopes=permitted_scopes,
            max_hops=1,
            is_event_query=False,
        )
    
    reranker = get_reranker()
    reranked_results = reranker.rerank(
        query=query,
        chunks=expanded_results,
        top_k=min(top_k, 10),
    )
    
    if not reranked_results:
        reranked_results = expanded_results[:top_k]
    
    context, sources = assemble_context(
        chunks=reranked_results,
        max_tokens=4000,
        demo_mode=demo_mode,
    )
    
    timeline: list[dict] = []
    if classified.route == QueryRoute.EVENT:
        timeline = enrich_timeline_docs(
            timeline_docs,
            qdrant_client,
            hybrid_results,
            expanded_results,
            reranked_results,
            sources,
        )
        for row in timeline:
            if row.get("created_at") is not None:
                row["created_at"] = _iso(row.get("created_at"))
        timeline = collapse_timeline_docs(timeline)
        sources = merge_timeline_into_sources(sources, timeline)
    
    metadata = {
        "route": classified.route.value,
        "is_event_pattern": classified.is_event_pattern,
        "ticket_ids": classified.ticket_ids,
        "github_refs": classified.github_refs,
        "num_hybrid_results": len(hybrid_results),
        "num_expanded_results": len(expanded_results),
        "num_reranked_results": len(reranked_results),
        "num_final_sources": len(sources),
    }
    
    logger.info(f"Pipeline complete: {classified.route.value}, {len(sources)} sources")
    
    return PipelineResult(
        answer_context=context,
        sources=sources,
        route=classified.route.value,
        entities=classified.entities,
        timeline=timeline,
        metadata=metadata,
    )
