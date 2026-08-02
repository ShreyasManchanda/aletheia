import hashlib
import hmac
import json
import os
from uuid import uuid4

import redis
from fastapi import APIRouter, Depends, Header, HTTPException, Request

from api.auth import require_auth


router = APIRouter(prefix="/ingest", tags=["ingestion"])


REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")
STREAM_NAME = "aletheia:webhooks"


def get_redis():
    return redis.from_url(REDIS_URL)


def _truthy_env(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def allow_insecure_webhooks() -> bool:
    """Local/demo only: accept unsigned webhooks when secrets are unset."""
    return _truthy_env("DEMO_MODE") or _truthy_env("ALLOW_INSECURE_WEBHOOKS")


def _require_webhook_secret(secret: str, provider: str) -> None:
    if secret:
        return
    if allow_insecure_webhooks():
        return
    raise HTTPException(
        status_code=503,
        detail=f"{provider} webhook secret not configured",
    )


def verify_jira_signature(secret_header: str | None, body: bytes) -> None:
    secret = os.environ.get("JIRA_WEBHOOK_SECRET", "")
    _require_webhook_secret(secret, "Jira")
    if not secret:
        return
    if not secret_header:
        raise HTTPException(status_code=401, detail="Missing signature")
    # Accept either raw shared secret or GitHub-style sha256=<hmac> header.
    if secret_header.startswith("sha256="):
        expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(secret_header, f"sha256={expected}"):
            raise HTTPException(status_code=401, detail="Invalid signature")
        return
    if not hmac.compare_digest(secret_header, secret):
        raise HTTPException(status_code=401, detail="Invalid signature")


def verify_github_signature(signature: str | None, body: bytes) -> None:
    token = os.environ.get("GITHUB_WEBHOOK_SECRET", "")
    _require_webhook_secret(token, "GitHub")
    if not token:
        return
    if not signature or not signature.startswith("sha256="):
        raise HTTPException(status_code=401, detail="Invalid signature")
    expected = hmac.new(token.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, f"sha256={expected}"):
        raise HTTPException(status_code=401, detail="Invalid signature")


def verify_slack_signature(signature: str | None, timestamp: str | None, body: bytes) -> None:
    secret = os.environ.get("SLACK_SIGNING_SECRET", "")
    _require_webhook_secret(secret, "Slack")
    if not secret:
        return
    if not signature or not timestamp:
        raise HTTPException(status_code=401, detail="Missing signature")
    base = f"v0:{timestamp}:{body.decode()}".encode()
    expected = "v0=" + hmac.new(secret.encode(), base, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="Invalid signature")


def push_to_stream(source: str, payload: dict) -> str:
    event_id = str(uuid4())
    r = get_redis()
    
    event_data = {
        "event_id": event_id,
        "source": source,
        "payload": json.dumps(payload),
    }
    
    r.xadd(STREAM_NAME, event_data)
    
    return event_id


@router.post("/jira")
async def ingest_jira(
    project: str = "KAFKA",
    max_results: int = 20,
    user_id: str = Depends(require_auth),
):
    payload = {
        "action": "bulk_pull",
        "project": project,
        "max_results": max_results,
    }
    
    event_id = push_to_stream("jira", payload)
    
    return {
        "status": "queued",
        "event_id": event_id,
        "source": "jira",
        "project": project,
        "user_id": user_id,
    }


@router.post("/jira/sync")
async def ingest_jira_sync(
    project: str = "KAFKA",
    max_results: int = 10,
    user_id: str = Depends(require_auth),
):
    from ingestion.connectors.jira import JiraConnector
    from ingestion.pipeline import run_pipeline
    from ingestion.linker import Linker
    from ingestion.entity_extractor import get_entity_extractor
    from storage.neo4j_client import get_neo4j
    
    connector = JiraConnector(project=project, max_results=max_results)
    chunks = await connector.ingest()
    
    if not chunks:
        return {
            "ingested": 0,
            "chunk_ids": [],
            "source": "jira",
            "project": project,
            "user_id": user_id,
        }
    
    result = run_pipeline(chunks, source="jira")
    
    neo4j = get_neo4j()
    extractor = get_entity_extractor()
    linker = Linker(extractor, neo4j)
    backfilled = linker.backfill_tier_b()
    
    return {
        "ingested": len(result.chunk_ids),
        "chunk_ids": result.chunk_ids[:10],
        "source": "jira",
        "project": project,
        "events_created": result.events_created,
        "edges_created": result.edges_created + backfilled,
        "errors": result.errors[:5] if result.errors else [],
        "user_id": user_id,
    }


@router.post("/github")
async def ingest_github(
    repo: str = "apache/kafka",
    max_results: int = 20,
    user_id: str = Depends(require_auth),
):
    payload = {
        "action": "bulk_pull",
        "repo": repo,
        "max_results": max_results,
    }
    
    event_id = push_to_stream("github", payload)
    
    return {
        "status": "queued",
        "event_id": event_id,
        "source": "github",
        "repo": repo,
        "user_id": user_id,
    }


@router.post("/github/sync")
async def ingest_github_sync(
    repo: str = "apache/kafka",
    max_results: int = 10,
    user_id: str = Depends(require_auth),
):
    from ingestion.connectors.github import GitHubConnector
    from ingestion.pipeline import run_pipeline
    from ingestion.linker import Linker
    from ingestion.entity_extractor import get_entity_extractor
    from storage.neo4j_client import get_neo4j
    
    connector = GitHubConnector(repo=repo, max_results=max_results)
    chunks = await connector.ingest()
    
    if not chunks:
        return {
            "ingested": 0,
            "chunk_ids": [],
            "source": "github",
            "repo": repo,
            "user_id": user_id,
        }
    
    result = run_pipeline(chunks, source="github")
    
    neo4j = get_neo4j()
    extractor = get_entity_extractor()
    linker = Linker(extractor, neo4j)
    backfilled = linker.backfill_tier_b()
    
    return {
        "ingested": len(result.chunk_ids),
        "chunk_ids": result.chunk_ids[:10],
        "source": "github",
        "repo": repo,
        "events_created": result.events_created,
        "edges_created": result.edges_created + backfilled,
        "errors": result.errors[:5] if result.errors else [],
        "user_id": user_id,
    }


@router.post("/slack")
async def ingest_slack(
    max_sessions: int = 100,
    user_id: str = Depends(require_auth),
):
    payload = {
        "action": "bulk_pull",
        "max_sessions": max_sessions,
    }
    
    event_id = push_to_stream("slack", payload)
    
    return {
        "status": "queued",
        "event_id": event_id,
        "source": "slack",
        "user_id": user_id,
    }


@router.post("/slack/sync")
async def ingest_slack_sync(
    max_sessions: int = 50,
    user_id: str = Depends(require_auth),
):
    from ingestion.connectors.slack import SlackConnector
    from ingestion.pipeline import run_pipeline
    from ingestion.linker import Linker
    from ingestion.entity_extractor import get_entity_extractor
    from storage.neo4j_client import get_neo4j
    
    connector = SlackConnector(max_sessions=max_sessions)
    chunks = await connector.ingest()
    
    if not chunks:
        return {
            "ingested": 0,
            "chunk_ids": [],
            "source": "slack",
            "user_id": user_id,
        }
    
    result = run_pipeline(chunks, source="slack")
    
    neo4j = get_neo4j()
    extractor = get_entity_extractor()
    linker = Linker(extractor, neo4j)
    backfilled = linker.backfill_tier_b()
    
    return {
        "ingested": len(result.chunk_ids),
        "chunk_ids": result.chunk_ids[:10],
        "source": "slack",
        "events_created": result.events_created,
        "edges_created": result.edges_created + backfilled,
        "errors": result.errors[:5] if result.errors else [],
        "user_id": user_id,
    }


@router.post("/webhook/jira")
async def webhook_jira(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
    x_aletheia_webhook_secret: str | None = Header(default=None),
):
    body = await request.body()
    verify_jira_signature(x_hub_signature_256 or x_aletheia_webhook_secret, body)
    payload = json.loads(body) if body else {}
    event_id = push_to_stream("jira", payload)
    
    return {
        "status": "queued",
        "event_id": event_id,
    }


@router.post("/webhook/github")
async def webhook_github(request: Request, x_hub_signature_256: str | None = Header(default=None)):
    body = await request.body()
    verify_github_signature(x_hub_signature_256, body)
    payload = json.loads(body) if body else {}
    event_id = push_to_stream("github", payload)
    
    return {
        "status": "queued",
        "event_id": event_id,
    }


@router.post("/webhook/slack")
async def webhook_slack(
    request: Request,
    x_slack_signature: str | None = Header(default=None),
    x_slack_request_timestamp: str | None = Header(default=None),
):
    body = await request.body()
    verify_slack_signature(x_slack_signature, x_slack_request_timestamp, body)
    payload = json.loads(body) if body else {}
    event_id = push_to_stream("slack", payload)
    
    return {
        "status": "queued",
        "event_id": event_id,
    }
