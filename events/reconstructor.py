import logging
from typing import Any
from dataclasses import dataclass, field

from shared.constants import DEGREE_CAP

logger = logging.getLogger(__name__)

_HYBRID_CHUNK_CAP = 20
_EVENT_CANDIDATE_CAP = 10


@dataclass
class TimelineResult:
    event_id: str
    event_title: str
    documents: list[dict] = field(default_factory=list)


def _events_from_hybrid(
    neo4j_client: Any,
    hybrid_results: list[dict],
) -> list[dict]:
    chunk_ids = [
        c.get("chunk_id")
        for c in hybrid_results[:_HYBRID_CHUNK_CAP]
        if c.get("chunk_id")
    ]
    if not chunk_ids:
        return []

    query = """
    MATCH (d:Document)-[:PART_OF]->(e:Event)
    WHERE d.chunk_id IN $chunk_ids
    WITH e, count(d) AS hits, collect(DISTINCT d.source) AS sources
    RETURN e.id AS event_id, e.title AS title, e.status AS status,
           e.primary_entities AS entities, e.started_at AS started_at,
           hits, size(sources) AS source_count
    ORDER BY source_count DESC, hits DESC
    LIMIT $limit
    """
    try:
        return neo4j_client._run(
            query,
            {"chunk_ids": chunk_ids, "limit": _EVENT_CANDIDATE_CAP},
        ) or []
    except Exception as e:
        logger.warning(f"Failed to seed events from hybrid chunks: {e}")
        return []


def _events_from_entities(
    neo4j_client: Any,
    event_entities: list[str],
) -> list[dict]:
    if not event_entities:
        return []

    query = """
    MATCH (e:Event)
    WHERE ANY(entity IN e.primary_entities WHERE entity IN $entities)
    RETURN e.id AS event_id, e.title AS title, e.status AS status,
           e.primary_entities AS entities, e.started_at AS started_at
    ORDER BY started_at ASC
    LIMIT $limit
    """
    try:
        rows = neo4j_client._run(
            query,
            {"entities": event_entities, "limit": _EVENT_CANDIDATE_CAP},
        ) or []
        for row in rows:
            row.setdefault("hits", 0)
        return rows
    except Exception as e:
        logger.warning(f"Failed to query events by entities: {e}")
        return []


def _merge_event_candidates(
    hybrid_events: list[dict],
    entity_events: list[dict],
) -> list[dict]:
    # Prefer search-grounded multi-source events over single-source mega-tickets.
    if hybrid_events:
        ranked = sorted(
            hybrid_events,
            key=lambda e: (
                -(e.get("source_count") or 0),
                -(e.get("hits") or 0),
                e.get("started_at") or "",
            ),
        )
        return ranked[:1]

    ranked = sorted(
        entity_events,
        key=lambda e: e.get("started_at") or "",
    )
    return ranked[:1]


def reconstruct_event_timeline(
    neo4j_client: Any,
    event_entities: list[str],
    permitted_scopes: list[str],
    hybrid_results: list[dict],
) -> tuple[list[dict], list[dict]]:
    if not neo4j_client or not neo4j_client._connected:
        logger.debug("Neo4j not connected, returning hybrid results")
        return [], hybrid_results

    hybrid_events = _events_from_hybrid(neo4j_client, hybrid_results)
    entity_events = _events_from_entities(neo4j_client, event_entities or [])
    events = _merge_event_candidates(hybrid_events, entity_events)

    if not events:
        logger.debug(
            "No events found (hybrid_hits=%d, entities=%s)",
            len(hybrid_events),
            (event_entities or [])[:3],
        )
        return [], hybrid_results

    all_timeline_docs: list[dict] = []

    for event in events:
        event_id = event.get("event_id")

        doc_query = f"""
        MATCH (d:Document)-[:PART_OF]->(e:Event {{id: $event_id}})
        WHERE d.source_scope IN $permitted_scopes
        WITH d
        ORDER BY d.created_at ASC
        LIMIT {DEGREE_CAP}
        RETURN d.chunk_id AS chunk_id, d.source AS source,
               d.source_scope AS source_scope, d.created_at AS created_at
        """

        try:
            docs = neo4j_client._run(
                doc_query,
                {"event_id": event_id, "permitted_scopes": permitted_scopes},
            )
        except Exception as e:
            logger.warning(f"Failed to query event documents: {e}")
            continue

        for doc in docs or []:
            all_timeline_docs.append({
                "chunk_id": doc.get("chunk_id"),
                "source": doc.get("source"),
                "source_scope": doc.get("source_scope"),
                "created_at": doc.get("created_at"),
                "event_id": event_id,
                "event_title": event.get("title", "Untitled Event"),
                "from_timeline": True,
            })

    if not all_timeline_docs:
        return [], hybrid_results

    all_timeline_docs.sort(key=lambda d: d.get("created_at") or "")

    timeline_sources: list[dict] = []
    seen_chunks: set[str] = set()

    for doc in all_timeline_docs:
        chunk_id = doc.get("chunk_id")
        if chunk_id and chunk_id not in seen_chunks:
            seen_chunks.add(chunk_id)
            timeline_sources.append(doc)

    combined = timeline_sources + hybrid_results
    combined_unique: dict[str, dict] = {}

    for doc in combined:
        chunk_id = doc.get("chunk_id")
        if chunk_id and chunk_id not in combined_unique:
            combined_unique[chunk_id] = doc

    merged_results = list(combined_unique.values())

    merged_results.sort(
        key=lambda d: (0 if d.get("from_timeline") else 1, d.get("created_at") or "")
    )

    logger.info(
        f"Reconstructed timeline: {len(timeline_sources)} docs from "
        f"{len(events)} events, {len(hybrid_results)} hybrid results"
    )

    return timeline_sources, merged_results


def get_event_by_id(
    neo4j_client: Any,
    event_id: str,
    permitted_scopes: list[str],
) -> dict | None:
    if not neo4j_client or not neo4j_client._connected:
        return None

    event_query = """
    MATCH (e:Event {id: $event_id})
    RETURN e.id AS event_id, e.title AS title, e.status AS status,
           e.primary_entities AS entities, e.started_at AS started_at,
           e.resolved_at AS resolved_at, e.sources AS sources
    """

    try:
        events = neo4j_client._run(event_query, {"event_id": event_id})
    except Exception as e:
        logger.warning(f"Failed to query event: {e}")
        return None

    if not events:
        return None

    event = events[0]

    doc_query = f"""
    MATCH (d:Document)-[:PART_OF]->(e:Event {{id: $event_id}})
    WHERE d.source_scope IN $permitted_scopes
    WITH d
    ORDER BY d.created_at ASC
    LIMIT {DEGREE_CAP}
    RETURN d.chunk_id AS chunk_id, d.source AS source,
           d.source_scope AS source_scope, d.created_at AS created_at
    """

    try:
        docs = neo4j_client._run(doc_query, {"event_id": event_id, "permitted_scopes": permitted_scopes})
    except Exception as e:
        logger.warning(f"Failed to query event documents: {e}")
        docs = []

    filtered_docs = docs or []

    return {
        "event_id": event.get("event_id"),
        "title": event.get("title"),
        "status": event.get("status"),
        "entities": event.get("entities", []),
        "started_at": event.get("started_at"),
        "resolved_at": event.get("resolved_at"),
        "sources": event.get("sources", []),
        "documents": filtered_docs,
    }
