import os

import redis
from fastapi import APIRouter
from fastapi.responses import JSONResponse


router = APIRouter()


def _check_qdrant() -> tuple[bool, str]:
    try:
        from storage.qdrant_client import get_qdrant
        client = get_qdrant()
        if client.health_check():
            return True, "connected"
        return False, "health check failed"
    except Exception as e:
        return False, str(e)


def _check_redis() -> tuple[bool, str]:
    try:
        redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379")
        r = redis.from_url(redis_url)
        r.ping()
        return True, "connected"
    except Exception as e:
        return False, str(e)


def _check_postgres() -> tuple[bool, str]:
    try:
        from storage.postgres_client import get_postgres
        client = get_postgres()
        if client.health_check():
            return True, "connected"
        return False, "health check failed"
    except Exception as e:
        return False, str(e)


def _check_neo4j() -> tuple[bool, str]:
    try:
        from storage.neo4j_client import get_neo4j
        client = get_neo4j()
        if client.health_check():
            return True, "connected"
        return False, "health check failed"
    except Exception as e:
        return False, str(e)


def _has_documents() -> bool:
    try:
        from storage.qdrant_client import COLLECTION_NAME, get_qdrant
        client = get_qdrant()
        result = client.client.count(collection_name=COLLECTION_NAME)
        return result.count > 0
    except Exception:
        return False


@router.get("/health")
async def health():
    checks = {}
    
    qdrant_ok, qdrant_msg = _check_qdrant()
    checks["qdrant"] = {"status": "ok" if qdrant_ok else "error", "message": qdrant_msg}
    
    redis_ok, redis_msg = _check_redis()
    checks["redis"] = {"status": "ok" if redis_ok else "error", "message": redis_msg}
    
    postgres_ok, postgres_msg = _check_postgres()
    checks["postgres"] = {"status": "ok" if postgres_ok else "error", "message": postgres_msg}
    
    neo4j_ok, neo4j_msg = _check_neo4j()
    checks["neo4j"] = {"status": "ok" if neo4j_ok else "error", "message": neo4j_msg}
    
    checks["documents"] = {
        "status": "ok" if _has_documents() else "empty",
        "message": "at least one document ingested" if _has_documents() else "no documents"
    }
    
    all_ok = (
        qdrant_ok
        and postgres_ok
        and neo4j_ok
        and checks["documents"]["status"] == "ok"
    )
    
    overall = "healthy" if all_ok else "unhealthy"
    
    response = {
        "status": overall,
        "checks": checks,
    }
    
    if not all_ok:
        return JSONResponse(content=response, status_code=503)

    return response
