import json
import logging
from typing import Any
from dataclasses import dataclass

from shared.types import NormalizedChunk
from storage.qdrant_client import get_qdrant
from ingestion.constants import LINKING_STREAM
from ingestion.entity_extractor import get_entity_extractor
from ingestion.linker import Linker
from events.detector import EventDetector

logger = logging.getLogger(__name__)

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


@dataclass
class PipelineResult:
    chunk_ids: list[str]
    events_created: int
    edges_created: int
    errors: list[str]


def run_pipeline(chunks: list[NormalizedChunk], source: str) -> PipelineResult:
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    qdrant = get_qdrant()
    extractor = get_entity_extractor()
    linker = Linker(extractor, neo4j)
    detector = EventDetector(neo4j)
    
    errors = []
    events_created = 0
    edges_created = 0
    
    logger.info(f"Pipeline starting: {len(chunks)} chunks from {source}")
    
    neo4j.ensure_index()
    
    for chunk in chunks:
        try:
            entities = extractor.extract(chunk.text, chunk.source_doc_id)
            chunk.entities = entities
        except Exception as e:
            logger.warning(f"Entity extraction failed for {chunk.chunk_id[:8]}: {e}")
            chunk.entities = []
    
    for chunk in chunks:
        try:
            extractor.update_idf(chunk.entities, chunk.source_doc_id)
        except Exception as e:
            logger.warning(f"IDF update failed for {chunk.source_doc_id}: {e}")
    
    seen_doc_ids = set()
    for chunk in chunks:
        if chunk.source_doc_id not in seen_doc_ids:
            seen_doc_ids.add(chunk.source_doc_id)
            try:
                extractor.finalize_idf(chunk.source_doc_id)
            except Exception as e:
                logger.warning(f"IDF finalize failed for {chunk.source_doc_id}: {e}")
    
    for chunk in chunks:
        try:
            neo4j.create_document_node(chunk)
            neo4j.create_entity_mentions(chunk.chunk_id, chunk.entities)
        except Exception as e:
            errors.append(f"Neo4j node creation failed: {chunk.chunk_id[:8]} - {e}")
            logger.error(f"Neo4j node creation failed for {chunk.chunk_id[:8]}: {e}")
    
    for chunk in chunks:
        try:
            tier_a_results = linker.run_tier_a(chunk)
            
            if tier_a_results:
                event_id = detector.detect_and_link(chunk, tier_a_results, extractor)
                if event_id:
                    events_created += 1
                edges_created += len(tier_a_results)
        except Exception as e:
            logger.warning(f"Tier A linking failed for {chunk.chunk_id[:8]}: {e}")
    
    try:
        _create_session_edges(chunks, neo4j)
    except Exception as e:
        logger.warning(f"Session edge creation failed: {e}")
    
    try:
        _create_thread_edges(chunks, neo4j)
    except Exception as e:
        logger.warning(f"Thread edge creation failed: {e}")
    
    for chunk in chunks:
        try:
            window_docs = neo4j.get_documents_in_window(
                hours=72,
                exclude_chunk_id=chunk.chunk_id,
                reference_time=chunk.created_at.isoformat(),
            )
            edges = linker.run_tier_b(chunk, window_docs)
            edges_created += edges
        except Exception as e:
            logger.warning(f"Tier B linking failed for {chunk.chunk_id[:8]}: {e}")
    
    chunk_ids = []
    for chunk in chunks:
        try:
            cid = qdrant.upsert_chunk(chunk)
            chunk_ids.append(cid)
            
            neo4j.update_document_qdrant_id(chunk.chunk_id, chunk.chunk_id)
        except Exception as e:
            errors.append(f"Qdrant upsert failed: {chunk.chunk_id[:8]} - {e}")
            logger.error(f"Qdrant upsert failed for {chunk.chunk_id[:8]}: {e}")
    
    try:
        _push_to_linking_stream(chunk_ids, source)
    except Exception as e:
        logger.warning(f"Failed to push to linking stream: {e}")
    
    logger.info(
        f"Pipeline complete: {len(chunk_ids)} chunks, "
        f"{events_created} events, {edges_created} edges"
    )
    
    return PipelineResult(
        chunk_ids=chunk_ids,
        events_created=events_created,
        edges_created=edges_created,
        errors=errors,
    )


def _create_session_edges(chunks: list[NormalizedChunk], neo4j) -> None:
    session_chunks = [
        c for c in chunks
        if c.source == "slack" and c.metadata.get("doc_type") == "session"
    ]
    
    if not session_chunks:
        return
    
    channels: dict[str, list[NormalizedChunk]] = {}
    for chunk in session_chunks:
        channel = chunk.source_scope
        if channel not in channels:
            channels[channel] = []
        channels[channel].append(chunk)
    
    for channel, channel_sessions in channels.items():
        all_sessions = neo4j.get_slack_session_chunks(channel)
        existing_ids = {s["chunk_id"] for s in all_sessions}

        for cs in channel_sessions:
            if cs.chunk_id in existing_ids:
                continue
            all_sessions.append({
                "chunk_id": cs.chunk_id,
                "created_at": cs.created_at.isoformat(),
                "source_native_id": cs.source_native_id,
                "message_count": cs.metadata.get("message_count", 1),
            })

        all_sessions.sort(key=lambda x: x.get("created_at", ""))

        from storage.postgres_client import get_postgres
        if get_postgres().is_channel_skipping_session_linking(channel):
            logger.info(f"Skipping NEXT_SESSION for high-volume channel: {channel}")
            continue
        
        for i in range(len(all_sessions) - 1):
            current = all_sessions[i]
            next_session = all_sessions[i + 1]
            
            if current["chunk_id"] == next_session["chunk_id"]:
                continue
            
            neo4j.create_relationship(
                current["chunk_id"],
                next_session["chunk_id"],
                "NEXT_SESSION",
                {"reason": "Adjacent sessions in channel"},
            )


def _create_thread_edges(chunks: list[NormalizedChunk], neo4j) -> None:
    session_chunks = [
        c for c in chunks
        if c.source == "slack" and c.metadata.get("doc_type") == "session"
    ]
    
    thread_chunks = [
        c for c in chunks
        if c.source == "slack" and c.metadata.get("doc_type") == "thread"
    ]
    
    if not session_chunks or not thread_chunks:
        return
    
    thread_ts_to_chunk_id: dict[str, str] = {}
    for tc in thread_chunks:
        thread_ts = tc.metadata.get("thread_ts", "")
        if thread_ts:
            thread_ts_to_chunk_id[thread_ts] = tc.chunk_id
    
    existing_threads = neo4j.get_thread_chunks()
    for t in existing_threads:
        thread_ts = t.get("thread_ts")
        chunk_id = t.get("chunk_id")
        if thread_ts and chunk_id:
            thread_ts_to_chunk_id[thread_ts] = chunk_id
    
    for sc in session_chunks:
        thread_parent_ts_list = sc.metadata.get("thread_parent_ts", [])
        
        if not thread_parent_ts_list:
            continue
        
        if isinstance(thread_parent_ts_list, str):
            thread_parent_ts_list = [thread_parent_ts_list]
        
        for parent_ts in thread_parent_ts_list:
            if parent_ts in thread_ts_to_chunk_id:
                thread_chunk_id = thread_ts_to_chunk_id[parent_ts]
                
                neo4j.create_relationship(
                    sc.chunk_id,
                    thread_chunk_id,
                    "SESSION_HAS_THREAD",
                    {"reason": f"Session contains thread parent {parent_ts}"},
                )


def _push_to_linking_stream(chunk_ids: list[str], source: str) -> None:
    if not REDIS_AVAILABLE or not chunk_ids:
        return
    
    import os
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379")
    
    try:
        r = redis.from_url(redis_url)
        
        for chunk_id in chunk_ids:
            event_data = {
                "chunk_id": chunk_id,
                "source": source,
            }
            r.xadd(LINKING_STREAM, event_data)
        
        logger.info(f"Pushed {len(chunk_ids)} chunks to {LINKING_STREAM}")
    except Exception as e:
        logger.warning(f"Redis push failed: {e}")
