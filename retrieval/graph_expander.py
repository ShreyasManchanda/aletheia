import logging
from typing import Any

from shared.constants import DEGREE_CAP

logger = logging.getLogger(__name__)


def expand_with_graph(
    hybrid_results: list[dict],
    neo4j_client: Any,
    permitted_scopes: list[str],
    max_hops: int = 1,
    is_event_query: bool = False,
) -> list[dict]:
    if not hybrid_results:
        return []
    
    if not neo4j_client or not neo4j_client._connected:
        logger.debug("Neo4j not connected, returning hybrid results unchanged")
        return hybrid_results
    
    chunk_ids = [r.get("chunk_id") for r in hybrid_results if r.get("chunk_id")]
    
    if not chunk_ids:
        return hybrid_results
    
    neighbor_chunks: dict[str, dict] = {}
    
    effective_hops = min(max_hops, 2) if is_event_query else 1
    
    for chunk_id in chunk_ids[:5]:
        try:
            neighbors = _get_neighbors_capped(neo4j_client, chunk_id, effective_hops)
            
            for neighbor in neighbors:
                neighbor_id = neighbor.get("chunk_id")
                if neighbor_id and neighbor_id not in neighbor_chunks:
                    neighbor_scope = neighbor.get("source_scope", "")
                    if neighbor_scope in permitted_scopes:
                        neighbor_chunks[neighbor_id] = neighbor
        except Exception as e:
            logger.warning(f"Graph expansion failed for {chunk_id[:8]}: {e}")
            continue
    
    all_chunks: dict[str, dict] = {}
    
    for result in hybrid_results:
        chunk_id = result.get("chunk_id")
        if chunk_id:
            all_chunks[chunk_id] = dict(result)
            all_chunks[chunk_id]["graph_expanded"] = False
    
    for neighbor_id, neighbor_data in neighbor_chunks.items():
        if neighbor_id not in all_chunks:
            neighbor_data["graph_expanded"] = True
            neighbor_data["score"] = 0.0
            neighbor_data["source"] = neighbor_data.get("source", "unknown")
            all_chunks[neighbor_id] = neighbor_data
    
    sorted_results = sorted(
        [r for r in all_chunks.values() if r.get("chunk_id")],
        key=lambda x: (
            0 if x.get("graph_expanded") else 1,
            -(x.get("hybrid_score") or x.get("score") or 0),
        ),
    )
    
    return sorted_results


def _get_neighbors_capped(neo4j_client: Any, chunk_id: str, max_hops: int) -> list[dict]:
    capped_hops = min(max_hops, 2)
    query = f"""
    MATCH (d:Document {{chunk_id: $chunk_id}})-[r:RELATED_TO*1..{capped_hops}]-(neighbor:Document)
    WITH neighbor, r
    LIMIT {DEGREE_CAP}
    RETURN neighbor.chunk_id AS chunk_id, neighbor.source AS source,
           neighbor.source_scope AS source_scope, neighbor.qdrant_id AS qdrant_id
    """
    
    try:
        results = neo4j_client._run(query, {"chunk_id": chunk_id})
        return results if results else []
    except Exception as e:
        logger.debug(f"Query failed for {chunk_id[:8]}: {e}")
        return []


