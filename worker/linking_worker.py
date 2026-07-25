import asyncio
import json
import logging
import os
import signal
import sys

from dotenv import load_dotenv
load_dotenv()

import redis


logger = logging.getLogger(__name__)


REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")
STREAM_NAME = "aletheia:linking"
CONSUMER_GROUP = "linking_workers"
CONSUMER_NAME = f"linker-{os.getpid()}"
BATCH_SIZE = 50
BATCH_TIMEOUT_MS = 30 * 60 * 1000
DEAD_LETTER_STREAM = "aletheia:linking:dead"
PASS2_THRESHOLD = 0.75
MAX_RETRIES = 3


def get_redis():
    return redis.from_url(REDIS_URL)


def ensure_consumer_group():
    r = get_redis()
    try:
        r.xgroup_create(STREAM_NAME, CONSUMER_GROUP, id="0", mkstream=True)
        logger.info(f"Created consumer group: {CONSUMER_GROUP}")
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" in str(e):
            logger.info(f"Consumer group already exists: {CONSUMER_GROUP}")
        else:
            raise


async def process_batch(messages: list[tuple]) -> dict:
    results = {"processed": 0, "edges_created": 0, "errors": [], "processed_chunk_ids": []}
    
    chunks_data: dict[str, dict] = {}
    
    for stream_id, data in messages:
        chunk_id = data.get("chunk_id", "")
        if not chunk_id:
            logger.warning(f"No chunk_id in message {stream_id[:16]}")
            continue
        
        chunk_data = await _fetch_chunk_data(chunk_id)
        if chunk_data:
            chunks_data[chunk_id] = chunk_data
            results["processed_chunk_ids"].append(chunk_id)
        else:
            logger.warning(f"Fetch returned None for chunk {chunk_id[:16]}")
    
    if not chunks_data:
        return results
    
    valid_pairs = _build_valid_pairs(chunks_data)
    
    if not valid_pairs:
        return results
    
    all_predictions = []
    batch_size = 100
    for batch_start in range(0, len(valid_pairs), batch_size):
        batch_pairs = valid_pairs[batch_start:batch_start + batch_size]
        predictions = await _call_llm_batch(chunks_data, batch_pairs)
        all_predictions.extend(predictions)
        if len(valid_pairs) > batch_size:
            logger.info(f"LLM batch {batch_start // batch_size + 1}/{(len(valid_pairs) - 1) // batch_size + 1}: {len(predictions)} predictions")
    
    for pred in all_predictions:
        chunk_a = pred.get("chunk_id_a")
        chunk_b = pred.get("chunk_id_b")
        confidence = pred.get("confidence", 0)
        reason = pred.get("reason", "")
        
        if confidence < PASS2_THRESHOLD:
            continue
        
        edge_created = await _create_pass2_edge(chunk_a, chunk_b, confidence, reason)
        if edge_created:
            results["edges_created"] += 1
    
    results["processed"] = len(chunks_data)
    return results


async def _fetch_chunk_data(chunk_id: str) -> dict | None:
    from storage.neo4j_client import get_neo4j
    from storage.qdrant_client import get_qdrant
    
    try:
        neo4j = get_neo4j()
        qdrant = get_qdrant()
        
        metadata = neo4j.get_chunk_metadata(chunk_id)
        payload = qdrant.retrieve_chunk(chunk_id)
        
        if not metadata and not payload:
            return None
        
        combined = {
            "chunk_id": chunk_id,
            "source": payload.get("source") if payload else metadata.get("source"),
            "source_scope_name": payload.get("source_scope_name", "") if payload else "",
            "author_email": payload.get("author_email", "") if payload else "",
            "created_at": payload.get("created_at") if payload else metadata.get("created_at"),
            "entities": payload.get("entities", []) if payload else [],
            "mentioned_ticket_ids": payload.get("mentioned_ticket_ids", []) if payload else [],
            "mentioned_issue_refs": payload.get("mentioned_issue_refs", []) if payload else [],
            "first_150_chars": payload.get("first_150_chars", "") if payload else "",
        }
        return combined
    except Exception as e:
        logger.warning(f"Failed to fetch chunk {chunk_id}: {e}")
        return None


def _build_valid_pairs(chunks_data: dict[str, dict]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    chunk_ids = list(chunks_data.keys())
    
    for i, id_a in enumerate(chunk_ids):
        for id_b in chunk_ids[i + 1:]:
            data_a = chunks_data.get(id_a, {})
            data_b = chunks_data.get(id_b, {})
            
            if (data_a.get("source") == "slack" and 
                data_b.get("source") == "slack" and
                data_a.get("source_scope_name") == data_b.get("source_scope_name")):
                continue
            
            pairs.append((id_a, id_b))
    
    return pairs


async def _call_llm_batch(chunks_data: dict[str, dict], pairs: list[tuple[str, str]]) -> list[dict]:
    try:
        from shared.llm_client import llm_complete
    except Exception:
        logger.warning("LLM client unavailable, skipping Pass 2")
        return []

    model = os.environ.get("LLM_LINKING_MODEL") or os.environ.get("LLM_MODEL", "llama-3.1-8b-instant")

    try:
        chunks_list = [
            {
                "chunk_id": chunk_id,
                "source": data.get("source"),
                "source_scope_name": data.get("source_scope_name"),
                "author_email": data.get("author_email"),
                "created_at": data.get("created_at"),
                "entities": data.get("entities", []),
                "mentioned_ticket_ids": data.get("mentioned_ticket_ids", []),
                "mentioned_issue_refs": data.get("mentioned_issue_refs", []),
                "first_150_chars": data.get("first_150_chars", "")[:100],
            }
            for chunk_id, data in chunks_data.items()
        ]

        pairs_list = [{"chunk_id_a": a, "chunk_id_b": b} for a, b in pairs]

        prompt = f"""Analyze these knowledge base chunks and determine which pairs are related to the same topic, incident, or discussion.

Chunks:
{json.dumps(chunks_list, indent=2)}

Consider these candidate pairs:
{json.dumps(pairs_list, indent=2)}

For each pair that seems related, output:
{{"chunk_id_a": "...", "chunk_id_b": "...", "related": true, "confidence": 0.0-1.0, "reason": "brief explanation"}}

Output JSON array. Only include pairs with confidence >= 0.5. Be conservative - prefer false negatives over false positives."""

        text = await asyncio.to_thread(
            llm_complete,
            prompt,
            model=model,
            max_tokens=2048,
            temperature=0.0,
            json_mode=True,
        )

        if not text:
            return []

        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0].strip()

        predictions = json.loads(text)
        return predictions if isinstance(predictions, list) else []
    except Exception as e:
        logger.error(f"LLM batch call failed: {e}")
        return []


async def _create_pass2_edge(chunk_id_a: str, chunk_id_b: str, confidence: float, reason: str) -> bool:
    from storage.neo4j_client import get_neo4j
    
    try:
        neo4j = get_neo4j()
        return neo4j.create_pass2_relationship(
            from_chunk_id=chunk_id_a,
            to_chunk_id=chunk_id_b,
            confidence=confidence,
            signals=["llm_semantic_match"],
            reason=reason,
        )
    except Exception as e:
        logger.error(f"Failed to create Pass 2 edge: {e}")
        return False


def acknowledge_messages(r: redis.Redis, messages: list[tuple]) -> None:
    for stream_id, _ in messages:
        try:
            r.xack(STREAM_NAME, CONSUMER_GROUP, stream_id)
        except Exception as e:
            logger.warning(f"Failed to ack message {stream_id}: {e}")


def send_to_dead_letter(r: redis.Redis, chunk_id: str, retries: int, error: str) -> None:
    r.xadd(DEAD_LETTER_STREAM, {
        "chunk_id": chunk_id,
        "retries": str(retries),
        "error": error,
    })


async def run_worker():
    logging.basicConfig(level=logging.INFO)
    ensure_consumer_group()
    
    r = get_redis()
    running = True
    
    def shutdown_handler(signum, frame):
        nonlocal running
        logger.info(f"Received signal {signum}, shutting down...")
        running = False
    
    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)
    
    logger.info(f"Worker started: {CONSUMER_NAME}")
    logger.info(f"Listening on stream: {STREAM_NAME}")
    logger.info(f"Batch size: {BATCH_SIZE}, timeout: {BATCH_TIMEOUT_MS/60000:.1f} min")
    
    retry_counts: dict[str, int] = {}
    
    while running:
        try:
            messages = r.xreadgroup(
                groupname=CONSUMER_GROUP,
                consumername=CONSUMER_NAME,
                streams={STREAM_NAME: ">"},
                count=BATCH_SIZE,
                block=BATCH_TIMEOUT_MS,
            )
            
            if not messages:
                continue
            
            batch = []
            for stream_name, stream_messages in messages:
                for msg_id, msg_data in stream_messages:
                    decoded = {k.decode(): v.decode() if isinstance(v, bytes) else v for k, v in msg_data.items()}
                    batch.append((msg_id, decoded))
            
            if batch:
                logger.info(f"Processing batch of {len(batch)} messages")
                results = await process_batch(batch)
                
                processed_chunk_ids = set(results.get("processed_chunk_ids", []))
                
                for stream_id, data in batch:
                    chunk_id = data.get("chunk_id", "")
                    if not chunk_id:
                        continue
                    if chunk_id in processed_chunk_ids:
                        continue
                    
                    retry_counts[chunk_id] = retry_counts.get(chunk_id, 0) + 1
                    
                    if retry_counts[chunk_id] >= MAX_RETRIES:
                        send_to_dead_letter(r, chunk_id, retry_counts[chunk_id], "Max retries exceeded")
                        logger.warning(f"Sent to dead letter: {chunk_id}")
                
                acknowledge_messages(r, batch)
                logger.info(f"Batch complete: {results['processed']} chunks, {results['edges_created']} edges")
        
        except redis.exceptions.ConnectionError as e:
            logger.error(f"Redis connection error: {e}")
            await asyncio.sleep(5)
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            await asyncio.sleep(1)
    
    logger.info("Worker stopped")


def main():
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
