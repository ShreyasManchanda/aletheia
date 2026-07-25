import asyncio
import logging
import os
import time
from dataclasses import dataclass

from setup.state import SetupState


logger = logging.getLogger(__name__)


@dataclass
class Progress:
    total: int = 0
    completed: int = 0
    errors: list[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class RateLimiter:
    def __init__(self, rate_per_minute: int = 30):
        self.interval = 60.0 / rate_per_minute
        self._last_call = 0.0
    
    async def acquire(self):
        now = time.time()
        elapsed = now - self._last_call
        if elapsed < self.interval:
            await asyncio.sleep(self.interval - elapsed)
        self._last_call = time.time()


async def phase_4_bulk_ingestion(state: SetupState) -> SetupState:
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    neo4j.ensure_index()
    
    ingestion_progress: dict[str, dict] = {}
    errors: list[str] = []
    total_chunks = 0
    
    rate_limiter = RateLimiter(rate_per_minute=int(os.environ.get("INGESTION_RATE_LIMIT", "30")))
    
    jira_task = _ingest_jira(rate_limiter)
    github_task = _ingest_github(rate_limiter)
    slack_task = _ingest_slack(rate_limiter)

    jira_progress = await jira_task
    github_progress = await github_task
    slack_progress = await slack_task
    
    ingestion_progress["jira"] = {
        "total": jira_progress.total,
        "completed": jira_progress.completed,
        "errors": jira_progress.errors,
    }
    total_chunks += jira_progress.completed
    errors.extend(jira_progress.errors)
    
    ingestion_progress["github"] = {
        "total": github_progress.total,
        "completed": github_progress.completed,
        "errors": github_progress.errors,
    }
    total_chunks += github_progress.completed
    errors.extend(github_progress.errors)
    
    ingestion_progress["slack"] = {
        "total": slack_progress.total,
        "completed": slack_progress.completed,
        "errors": slack_progress.errors,
    }
    total_chunks += slack_progress.completed
    errors.extend(slack_progress.errors)
    
    await _detect_high_volume_channels()
    
    error = "" if not errors else f"Errors: {len(errors)} items failed"
    
    return {
        **state,
        "ingestion_progress": ingestion_progress,
        "phase": 4,
        "error": error,
    }


async def _ingest_jira(rate_limiter: RateLimiter) -> Progress:
    from ingestion.connectors.jira import JiraConnector
    from ingestion.pipeline import run_pipeline
    
    progress = Progress()
    
    try:
        project = os.environ.get("JIRA_PROJECT", "KAFKA")
        connector = JiraConnector(project=project)
        
        await rate_limiter.acquire()
        
        chunks = await connector.ingest()
        progress.total = len(chunks)
        
        if chunks:
            result = run_pipeline(chunks, source="jira")
            progress.completed = len(result.chunk_ids)
            progress.errors = result.errors[:10]
            logger.info(f"Ingested {progress.completed} Jira chunks")
    except Exception as e:
        logger.error(f"Jira ingestion failed: {e}")
        progress.errors.append(str(e))
    
    return progress


async def _ingest_github(rate_limiter: RateLimiter) -> Progress:
    from ingestion.connectors.github import GitHubConnector
    from ingestion.pipeline import run_pipeline
    
    progress = Progress()
    
    try:
        repo = os.environ.get("GITHUB_REPO", "apache/kafka")
        connector = GitHubConnector(repo=repo)
        
        await rate_limiter.acquire()
        
        chunks = await connector.ingest()
        progress.total = len(chunks)
        
        if chunks:
            result = run_pipeline(chunks, source="github")
            progress.completed = len(result.chunk_ids)
            progress.errors = result.errors[:10]
            logger.info(f"Ingested {progress.completed} GitHub chunks")
    except Exception as e:
        logger.error(f"GitHub ingestion failed: {e}")
        progress.errors.append(str(e))
    
    return progress


async def _ingest_slack(rate_limiter: RateLimiter) -> Progress:
    from ingestion.connectors.slack import SlackConnector
    from ingestion.pipeline import run_pipeline
    
    progress = Progress()
    
    try:
        connector = SlackConnector()
        
        await rate_limiter.acquire()
        
        chunks = await connector.ingest()
        progress.total = len(chunks)
        
        if chunks:
            result = run_pipeline(chunks, source="slack")
            progress.completed = len(result.chunk_ids)
            progress.errors = result.errors[:10]
            logger.info(f"Ingested {progress.completed} Slack chunks")
    except Exception as e:
        logger.error(f"Slack ingestion failed: {e}")
        progress.errors.append(str(e))
    
    return progress


async def _detect_high_volume_channels() -> None:
    from storage.neo4j_client import get_neo4j
    from storage.postgres_client import get_postgres
    from ingestion.constants import HIGH_VOLUME_THRESHOLD
    
    neo4j = get_neo4j()
    
    sessions = neo4j.get_all_slack_sessions()
    
    channel_counts: dict[str, int] = {}
    for session in sessions:
        channel = session.get("channel", "")
        if channel:
            channel_counts[channel] = channel_counts.get(channel, 0) + session.get("message_count", 1)
    
    pg = get_postgres()
    conn = pg._get_conn()
    with conn.cursor() as cur:
        for channel_id, count in channel_counts.items():
            if count > HIGH_VOLUME_THRESHOLD:
                cur.execute(
                    """
                    UPDATE scope_registry
                    SET skip_session_linking = TRUE
                    WHERE scope_id = %s
                    """,
                    (channel_id,)
                )
                logger.info(f"Marking {channel_id} as high-volume (skip_session_linking)")
    conn.commit()
