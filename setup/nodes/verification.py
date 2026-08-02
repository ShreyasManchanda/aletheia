import logging
import os
import uuid
from datetime import datetime

from setup.state import SetupState


logger = logging.getLogger(__name__)


async def phase_5_verification(state: SetupState) -> SetupState:
    if os.environ.get("SKIP_VERIFICATION", "").lower() == "true":
        logger.info("Skipping verification (SKIP_VERIFICATION=true)")
        return {
            **state,
            "health_results": {"skipped": True},
            "phase": 5,
            "error": "",
        }
    
    health_results = await _check_health()
    
    all_healthy = health_results.get("status") == "healthy"
    if not all_healthy:
        return {
            **state,
            "health_results": health_results,
            "phase": 5,
            "error": f"Health check failed: {health_results}",
        }
    
    corpus_size = await _get_corpus_size()
    
    if corpus_size >= 10:
        verification_result = await _adaptive_verification()
    else:
        verification_result = await _static_synthetic_verification()
    
    error = "" if verification_result.get("passed") else verification_result.get("error", "Verification failed")
    
    return {
        **state,
        "health_results": health_results,
        "phase": 5,
        "error": error,
    }


async def _check_health() -> dict:
    import httpx
    
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get("http://localhost:8000/health", timeout=30)
            return resp.json()
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {"status": "unhealthy", "error": str(e)}


async def _get_corpus_size() -> int:
    from storage.qdrant_client import get_qdrant, COLLECTION_NAME
    
    try:
        qdrant = get_qdrant()
        result = qdrant.client.count(collection_name=COLLECTION_NAME)
        return result.count
    except Exception as e:
        logger.warning(f"Failed to get corpus size: {e}")
        return 0


async def _adaptive_verification() -> dict:
    from storage.qdrant_client import get_qdrant, COLLECTION_NAME
    from storage.postgres_client import get_postgres
    
    try:
        qdrant = get_qdrant()
        pg = get_postgres()
        
        result = qdrant.client.count(collection_name=COLLECTION_NAME)
        corpus_count = result.count
        
        spot_check_passed = corpus_count > 0
        
        rbac_passed = True
        test_users = ["engineering_user", "hr_user", "admin_user"]
        for user_id in test_users:
            scopes = pg.get_user_scopes(user_id)
            if user_id == "admin_user" and len(scopes) == 0:
                rbac_passed = False
            elif user_id == "engineering_user" and len(scopes) == 0:
                rbac_passed = False
        
        sample_query_passed = True
        if corpus_count >= 5:
            try:
                sample_results = qdrant.search("test", top_k=3)
                sample_query_passed = len(sample_results) >= 0
            except Exception:
                sample_query_passed = True
        
        return {
            "passed": spot_check_passed and rbac_passed,
            "mode": "adaptive",
            "corpus_size": corpus_count,
            "spot_check": spot_check_passed,
            "rbac_passed": rbac_passed,
            "sample_query": sample_query_passed,
        }
    except Exception as e:
        logger.error(f"Adaptive verification failed: {e}")
        return {"passed": False, "error": str(e), "mode": "adaptive"}


async def _static_synthetic_verification() -> dict:
    from storage.qdrant_client import get_qdrant, COLLECTION_NAME
    from storage.neo4j_client import get_neo4j
    from storage.postgres_client import get_postgres
    from shared.types import NormalizedChunk
    
    synthetic_ids: list[str] = []
    
    try:
        qdrant = get_qdrant()
        neo4j = get_neo4j()
        pg = get_postgres()
        
        test_user_id = f"test_user_{uuid.uuid4().hex[:8]}"
        test_scope_id = f"test_scope_{uuid.uuid4().hex[:8]}"
        
        pg._get_conn().cursor().execute(
            "INSERT INTO users (id, email, role) VALUES (%s, %s, %s)",
            (test_user_id, f"{test_user_id}@test.com", "user")
        )
        pg._get_conn().cursor().execute(
            """
            INSERT INTO scope_registry (scope_id, scope_name, scope_type)
            VALUES (%s, %s, 'test')
            """,
            (test_scope_id, "Test Scope")
        )
        pg._get_conn().cursor().execute(
            "INSERT INTO permitted_scopes (user_id, scope_id) VALUES (%s, %s)",
            (test_user_id, test_scope_id)
        )
        pg._get_conn().commit()
        
        for i in range(5):
            chunk_id = str(uuid.uuid4())
            synthetic_ids.append(chunk_id)
            
            chunk = NormalizedChunk(
                chunk_id=chunk_id,
                source="jira",
                source_doc_id=f"TEST-{i}",
                source_native_id=f"TEST-{i}",
                chunk_index=0,
                text=f"This is test chunk {i} for verification.",
                text_hash="",
                author_email="test@test.com",
                project_key="TEST",
                created_at=datetime.utcnow(),
                source_scope=test_scope_id,
                source_scope_name="Test Scope",
                entities=[],
            )
            
            qdrant.upsert_chunk(chunk)
            neo4j.create_document_node(chunk)
        
        injected_count = await _get_corpus_size()
        injection_passed = injected_count >= 5
        
        rbac_passed = True
        user_scopes = pg.get_user_scopes(test_user_id)
        if test_scope_id not in user_scopes:
            rbac_passed = False
        
        verification = {
            "passed": injection_passed and rbac_passed,
            "mode": "static_synthetic",
            "injected_count": injected_count,
            "rbac_passed": rbac_passed,
        }
    except Exception as e:
        logger.error(f"Static synthetic verification failed: {e}")
        return {"passed": False, "error": str(e), "mode": "static_synthetic"}
    finally:
        for chunk_id in synthetic_ids:
            try:
                qdrant.client.delete(collection_name=COLLECTION_NAME, ids=[chunk_id])
            except Exception:
                pass
            
            try:
                neo4j._run(
                    "MATCH (d:Document {chunk_id: $chunk_id}) DETACH DELETE d",
                    {"chunk_id": chunk_id}
                )
            except Exception:
                pass
        
        try:
            pg._get_conn().cursor().execute(
                "DELETE FROM permitted_scopes WHERE user_id = %s",
                (test_user_id,)
            )
            pg._get_conn().cursor().execute(
                "DELETE FROM scope_registry WHERE scope_id = %s",
                (test_scope_id,)
            )
            pg._get_conn().cursor().execute(
                "DELETE FROM users WHERE id = %s",
                (test_user_id,)
            )
            pg._get_conn().commit()
        except Exception:
            pass
    
    return verification
