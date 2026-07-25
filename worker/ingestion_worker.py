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
STREAM_NAME = "aletheia:webhooks"
CONSUMER_GROUP = "ingestion_workers"
CONSUMER_NAME = f"worker-{os.getpid()}"
BATCH_WINDOW_SECONDS = 5
PERMISSION_EVENT_TYPES = {
    "member_joined_channel", "member_left_channel",
    "member_joined_project", "member_left_project",
}


def handle_permission_event(payload: dict) -> None:
    from storage.postgres_client import get_postgres
    
    event_type = payload.get("event_type", "")
    user_id = payload.get("user_id", "")
    scope_id = payload.get("scope_id") or payload.get("channel_id") or payload.get("project_key", "")
    
    if not user_id or not scope_id:
        logger.warning(f"Invalid permission event: {payload}")
        return
    
    pg = get_postgres()
    
    if "joined" in event_type:
        pg.add_user_scope(user_id, scope_id)
        logger.info(f"Added scope {scope_id} for user {user_id}")
    elif "left" in event_type:
        pg.remove_user_scope(user_id, scope_id)
        logger.info(f"Removed scope {scope_id} for user {user_id}")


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
    from ingestion.connectors.jira import JiraConnector
    from ingestion.connectors.github import GitHubConnector
    from ingestion.connectors.slack import SlackConnector
    from ingestion.pipeline import run_pipeline
    from ingestion.linker import Linker
    from ingestion.entity_extractor import get_entity_extractor
    from storage.neo4j_client import get_neo4j
    
    results = {"jira": 0, "github": 0, "slack": 0, "errors": [], "events": 0, "edges": 0, "permission_events": 0}
    
    jira_payloads = []
    github_payloads = []
    slack_payloads = []
    
    for stream_id, data in messages:
        source = data.get("source", "")
        payload_str = data.get("payload", "{}")
        
        try:
            payload = json.loads(payload_str) if isinstance(payload_str, str) else payload_str
        except json.JSONDecodeError:
            payload = {}
        
        event_type = payload.get("event_type", "")
        if event_type in PERMISSION_EVENT_TYPES:
            handle_permission_event(payload)
            results["permission_events"] += 1
            continue
        
        if source == "jira":
            jira_payloads.append(payload)
        elif source == "github":
            github_payloads.append(payload)
        elif source == "slack":
            slack_payloads.append(payload)
    
    if jira_payloads:
        try:
            all_chunks = []
            for payload in jira_payloads:
                project = payload.get("project", "KAFKA")
                max_results = payload.get("max_results", 20)
                
                connector = JiraConnector(project=project, max_results=max_results)
                chunks = await connector.ingest()
                all_chunks.extend(chunks)
            
            if all_chunks:
                pipeline_result = run_pipeline(all_chunks, source="jira")
                results["jira"] = len(pipeline_result.chunk_ids)
                results["events"] += pipeline_result.events_created
                results["edges"] += pipeline_result.edges_created
                results["errors"].extend(pipeline_result.errors)
            
            logger.info(f"Ingested {results['jira']} Jira chunks from {len(jira_payloads)} payload(s)")
        except Exception as e:
            results["errors"].append(f"jira: {str(e)}")
            logger.error(f"Jira ingestion error: {e}")
    
    if github_payloads:
        try:
            all_chunks = []
            for payload in github_payloads:
                repo = payload.get("repo", "apache/kafka")
                max_results = payload.get("max_results", 20)
                
                connector = GitHubConnector(repo=repo, max_results=max_results)
                chunks = await connector.ingest()
                all_chunks.extend(chunks)
            
            if all_chunks:
                pipeline_result = run_pipeline(all_chunks, source="github")
                results["github"] = len(pipeline_result.chunk_ids)
                results["events"] += pipeline_result.events_created
                results["edges"] += pipeline_result.edges_created
                results["errors"].extend(pipeline_result.errors)
            
            logger.info(f"Ingested {results['github']} GitHub chunks from {len(github_payloads)} payload(s)")
        except Exception as e:
            results["errors"].append(f"github: {str(e)}")
            logger.error(f"GitHub ingestion error: {e}")
    
    if slack_payloads:
        try:
            max_sessions = max((p.get("max_sessions", 100) for p in slack_payloads), default=100)
            
            connector = SlackConnector(max_sessions=max_sessions)
            chunks = await connector.ingest()
            
            if chunks:
                pipeline_result = run_pipeline(chunks, source="slack")
                results["slack"] = len(pipeline_result.chunk_ids)
                results["events"] += pipeline_result.events_created
                results["edges"] += pipeline_result.edges_created
                results["errors"].extend(pipeline_result.errors)
            
            logger.info(f"Ingested {results['slack']} Slack chunks from {len(slack_payloads)} payload(s)")
        except Exception as e:
            results["errors"].append(f"slack: {str(e)}")
            logger.error(f"Slack ingestion error: {e}")
    
    neo4j = get_neo4j()
    extractor = get_entity_extractor()
    linker = Linker(extractor, neo4j)
    try:
        backfilled = linker.backfill_tier_b()
        results["edges"] += backfilled
    except Exception as e:
        logger.error(f"Tier B backfill error: {e}")
    
    return results


def acknowledge_messages(r: redis.Redis, messages: list[tuple]) -> None:
    for stream_id, _ in messages:
        try:
            r.xack(STREAM_NAME, CONSUMER_GROUP, stream_id)
        except Exception as e:
            logger.warning(f"Failed to ack message {stream_id}: {e}")


async def run_worker():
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
    logger.info(f"Batch window: {BATCH_WINDOW_SECONDS} seconds")
    
    while running:
        try:
            messages = r.xreadgroup(
                groupname=CONSUMER_GROUP,
                consumername=CONSUMER_NAME,
                streams={STREAM_NAME: ">"},
                count=100,
                block=BATCH_WINDOW_SECONDS * 1000,
            )
            
            if not messages:
                continue
            
            batch = []
            for stream_name, stream_messages in messages:
                for msg_id, msg_data in stream_messages:
                    batch.append((msg_id, msg_data))
            
            if batch:
                logger.info(f"Processing batch of {len(batch)} messages")
                results = await process_batch(batch)
                acknowledge_messages(r, batch)
                
                total = results["jira"] + results["github"] + results["slack"]
                if results["errors"]:
                    logger.info(f"Batch complete: {total} chunks ingested, {len(results['errors'])} errors")
                else:
                    logger.info(f"Batch complete: {total} chunks ingested")
        
        except redis.exceptions.ConnectionError as e:
            logger.error(f"Redis connection error: {e}")
            await asyncio.sleep(5)
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            await asyncio.sleep(1)
    
    logger.info("Worker stopped")


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
