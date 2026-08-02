from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.auth import require_auth
from retrieval.rbac import get_permitted_scopes
from storage.neo4j_client import get_neo4j
from shared.constants import DEGREE_CAP


router = APIRouter(prefix="/events", tags=["events"])


class GraphNode(BaseModel):
    id: str
    type: Literal["event", "slack", "jira", "github"]
    label: str
    source_doc_id: str | None


class GraphEdge(BaseModel):
    source: str
    target: str
    relationship: str


class EventGraphResponse(BaseModel):
    event_id: str
    nodes: list[GraphNode]
    edges: list[GraphEdge]


@router.get("/{event_id}/graph", response_model=EventGraphResponse)
async def get_event_graph(
    event_id: str,
    user_id: str = Depends(require_auth),
) -> EventGraphResponse:
    neo4j = get_neo4j()
    permitted_scopes = get_permitted_scopes(user_id)

    if not neo4j or not neo4j._connected:
        raise HTTPException(status_code=503, detail="Neo4j unavailable")

    # Verify the event exists.
    event_result = neo4j._run(
        "MATCH (e:Event {id: $event_id}) RETURN e.id AS id, e.title AS title",
        {"event_id": event_id},
    )
    if not event_result:
        raise HTTPException(status_code=404, detail="Event not found")

    raw_event_title = event_result[0].get("title") or "Untitled Event"

    # RBAC: only chunks whose source_scope is permitted may appear.
    # Redact title when the caller has no scopes (avoid leaking event names).
    if not permitted_scopes:
        return EventGraphResponse(
            event_id=event_id,
            nodes=[
                GraphNode(
                    id=event_id,
                    type="event",
                    label="Event",
                    source_doc_id=None,
                )
            ],
            edges=[],
        )

    docs = neo4j._run(
        f"""
        MATCH (d:Document)-[:PART_OF]->(e:Event {{id: $event_id}})
        WHERE d.source_scope IN $permitted_scopes
        WITH d
        ORDER BY d.created_at ASC
        LIMIT {DEGREE_CAP}
        RETURN d.chunk_id AS chunk_id, d.source AS source,
               d.source_native_id AS source_native_id,
               d.source_scope AS source_scope
        """,
        {"event_id": event_id, "permitted_scopes": permitted_scopes},
    )

    chunk_ids = [doc["chunk_id"] for doc in docs or []]
    # Only expose the real title when the user can see at least one related doc.
    event_title = raw_event_title if chunk_ids else "Event"

    edges: list[GraphEdge] = []
    if chunk_ids:
        # PART_OF edges from chunk -> event.
        for chunk_id in chunk_ids:
            edges.append(
                GraphEdge(
                    source=chunk_id,
                    target=event_id,
                    relationship="PART_OF",
                )
            )

        # RELATED_TO edges between permitted chunks in this event.
        rels = neo4j._run(
            f"""
            MATCH (a:Document)-[r:RELATED_TO]->(b:Document)
            WHERE a.chunk_id IN $chunk_ids AND b.chunk_id IN $chunk_ids
            RETURN a.chunk_id AS source, b.chunk_id AS target
            LIMIT {DEGREE_CAP}
            """,
            {"chunk_ids": chunk_ids},
        )
        for rel in rels or []:
            edges.append(
                GraphEdge(
                    source=rel["source"],
                    target=rel["target"],
                    relationship="RELATED_TO",
                )
            )

    nodes: list[GraphNode] = [
        GraphNode(
            id=event_id,
            type="event",
            label=event_title,
            source_doc_id=None,
        )
    ]
    for doc in docs or []:
        source_value = doc.get("source")
        if source_value not in ("slack", "jira", "github"):
            source_value = "slack"  # defensive fallback
        nodes.append(
            GraphNode(
                id=doc["chunk_id"],
                type=source_value,
                label=doc.get("source_native_id") or doc["chunk_id"],
                source_doc_id=doc.get("source_native_id"),
            )
        )

    return EventGraphResponse(
        event_id=event_id,
        nodes=nodes,
        edges=edges,
    )
