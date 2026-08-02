import logging
import os
import sys
import jwt
import httpx
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

BASE_URL = os.environ.get("API_URL", "http://localhost:8000")
JWT_SECRET = os.environ.get("JWT_SECRET", "your-secret-key-here")


def get_auth_headers() -> dict:
    token = jwt.encode({"sub": "test-user"}, JWT_SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def test_health_check():
    try:
        resp = httpx.get(f"{BASE_URL}/health", timeout=30)
    except (httpx.ConnectError, httpx.ReadTimeout) as exc:
        pytest.skip(f"API not reachable at {BASE_URL}: {exc}")
    assert resp.status_code == 200
    data = resp.json()
    logger.debug(f"Health: {data}")


def _pipeline_importable() -> bool:
    try:
        from ingestion.pipeline import run_pipeline  # noqa: F401
        return True
    except Exception:
        return False


def _live_ingest_enabled() -> bool:
    return os.environ.get("RUN_LIVE_INGEST", "").strip().lower() in ("1", "true", "yes")


@pytest.mark.skipif(not _pipeline_importable(), reason="ingestion pipeline unavailable (e.g. spaCy/blis)")
@pytest.mark.skipif(not _live_ingest_enabled(), reason="Set RUN_LIVE_INGEST=1 for live sync ingest (network, slow)")
def test_ingest_jira_sync():
    headers = get_auth_headers()
    
    resp = httpx.post(
        f"{BASE_URL}/ingest/jira/sync",
        params={"project": "KAFKA", "max_results": 15},
        headers=headers,
        timeout=120,
    )
    
    assert resp.status_code == 200, f"Status: {resp.status_code}, Body: {resp.text}"
    data = resp.json()
    logger.debug(f"Jira: ingested={data.get('ingested')}, events={data.get('events_created')}, edges={data.get('edges_created')}")
    
    assert data.get("ingested", 0) > 0, "No Jira chunks ingested"
    assert data.get("source") == "jira"


@pytest.mark.skipif(not _pipeline_importable(), reason="ingestion pipeline unavailable (e.g. spaCy/blis)")
@pytest.mark.skipif(not _live_ingest_enabled(), reason="Set RUN_LIVE_INGEST=1 for live sync ingest (network, slow)")
def test_ingest_github_sync():
    headers = get_auth_headers()
    
    resp = httpx.post(
        f"{BASE_URL}/ingest/github/sync",
        params={"repo": "apache/kafka", "max_results": 15},
        headers=headers,
        timeout=120,
    )
    
    assert resp.status_code == 200, f"Status: {resp.status_code}, Body: {resp.text}"
    data = resp.json()
    logger.debug(f"GitHub: ingested={data.get('ingested')}, events={data.get('events_created')}, edges={data.get('edges_created')}")
    
    assert data.get("ingested", 0) > 0, "No GitHub chunks ingested"
    assert data.get("source") == "github"


@pytest.mark.skipif(not _pipeline_importable(), reason="ingestion pipeline unavailable (e.g. spaCy/blis)")
@pytest.mark.skipif(not _live_ingest_enabled(), reason="Set RUN_LIVE_INGEST=1 for live sync ingest (network, slow)")
def test_ingest_slack_sync():
    headers = get_auth_headers()
    
    resp = httpx.post(
        f"{BASE_URL}/ingest/slack/sync",
        params={"max_sessions": 50},
        headers=headers,
        timeout=120,
    )
    
    assert resp.status_code == 200, f"Status: {resp.status_code}, Body: {resp.text}"
    data = resp.json()
    logger.debug(f"Slack: ingested={data.get('ingested')}, events={data.get('events_created')}, edges={data.get('edges_created')}")
    
    assert data.get("ingested", 0) > 0, "No Slack chunks ingested"
    assert data.get("source") == "slack"


def test_neo4j_document_nodes():
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    
    assert neo4j.health_check(), "Neo4j not healthy"
    
    result = neo4j._run("MATCH (d:Document) RETURN count(d) AS count")
    assert len(result) > 0, "No result from Neo4j"
    doc_count = result[0].get("count", 0)
    logger.debug(f"Document nodes: {doc_count}")
    assert doc_count > 0, "No Document nodes in Neo4j"
    
    result = neo4j._run("MATCH (d:JiraTicket) RETURN count(d) AS count")
    jira_count = result[0].get("count", 0) if result else 0
    logger.debug(f"JiraTicket nodes: {jira_count}")
    assert jira_count > 0, "No JiraTicket nodes"
    
    result = neo4j._run("MATCH (d:GitHubPR) RETURN count(d) AS count")
    pr_count = result[0].get("count", 0) if result else 0
    
    result = neo4j._run("MATCH (d:GitHubIssue) RETURN count(d) AS count")
    issue_count = result[0].get("count", 0) if result else 0
    
    result = neo4j._run("MATCH (d:GitHubCommit) RETURN count(d) AS count")
    commit_count = result[0].get("count", 0) if result else 0
    
    github_total = pr_count + issue_count + commit_count
    logger.debug(f"GitHub nodes: PR={pr_count}, Issue={issue_count}, Commit={commit_count}")
    assert github_total > 0, "No GitHub nodes"
    
    result = neo4j._run("MATCH (d:SlackSession) RETURN count(d) AS count")
    session_count = result[0].get("count", 0) if result else 0
    
    result = neo4j._run("MATCH (d:SlackThread) RETURN count(d) AS count")
    thread_count = result[0].get("count", 0) if result else 0
    
    logger.debug(f"Slack nodes: Session={session_count}, Thread={thread_count}")
    assert session_count > 0, "No SlackSession nodes"


def test_neo4j_related_to_edges():
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    
    result = neo4j._run("MATCH ()-[r:RELATED_TO]->() RETURN count(r) AS count")
    edge_count = result[0].get("count", 0) if result else 0
    logger.debug(f"RELATED_TO edges: {edge_count}")
    assert edge_count > 0, "No RELATED_TO edges created"
    
    result = neo4j._run("""
        MATCH ()-[r:RELATED_TO]->()
        WHERE r.pass = 1
        RETURN r.confidence AS confidence, r.reason AS reason
        LIMIT 5
    """)
    for r in result:
        logger.debug(f"  Edge: confidence={r.get('confidence')}, reason={r.get('reason')}")


def test_neo4j_event_nodes():
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    
    result = neo4j._run("MATCH (e:Event) RETURN count(e) AS count")
    event_count = result[0].get("count", 0) if result else 0
    logger.debug(f"Event nodes: {event_count}")
    
    if event_count > 0:
        result = neo4j._run("""
            MATCH (e:Event)
            RETURN e.id AS id, e.title AS title, e.status AS status, e.sources AS sources
            LIMIT 5
        """)
        for r in result:
            logger.debug(f"  Event: {r.get('id', '')[:8]} '{r.get('title', '')}' sources={r.get('sources')}")
    
    result = neo4j._run("""
        MATCH (e:Event)<-[:PART_OF]-(d:Document)
        WITH e, collect(DISTINCT d.source) AS sources
        WHERE size(sources) >= 2
        RETURN e.id AS id, e.title AS title, sources
    """)
    
    multi_source_events = len(result)
    logger.debug(f"Events linking 2+ sources: {multi_source_events}")
    
    if multi_source_events == 0 and event_count > 0:
        logger.warning("Events exist but none link multiple sources")


def test_neo4j_next_session_edges():
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    
    result = neo4j._run("MATCH ()-[r:NEXT_SESSION]->() RETURN count(r) AS count")
    edge_count = result[0].get("count", 0) if result else 0
    logger.debug(f"NEXT_SESSION edges: {edge_count}")


def test_neo4j_session_has_thread_edges():
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    
    result = neo4j._run("MATCH ()-[r:SESSION_HAS_THREAD]->() RETURN count(r) AS count")
    edge_count = result[0].get("count", 0) if result else 0
    logger.debug(f"SESSION_HAS_THREAD edges: {edge_count}")


def test_graph_expansion():
    from storage.neo4j_client import get_neo4j
    
    neo4j = get_neo4j()
    
    result = neo4j._run("""
        MATCH (d:Document)-[r:RELATED_TO*1..2]-(neighbor:Document)
        WHERE d.source = 'slack' AND neighbor.source = 'jira'
        RETURN d.chunk_id AS slack_id, neighbor.chunk_id AS jira_id
        LIMIT 10
    """)
    
    cross_source_links = len(result)
    logger.debug(f"Slack->Jira links via graph traversal: {cross_source_links}")
    
    if cross_source_links > 0:
        for r in result[:3]:
            logger.debug(f"  {r.get('slack_id', '')[:8]} -> {r.get('jira_id', '')[:8]}")


def test_qdrant_search():
    from storage.qdrant_client import get_qdrant
    
    qdrant = get_qdrant()
    
    results = qdrant.search("KAFKA-20720", top_k=5)
    logger.debug(f"Search results for 'KAFKA-20720': {len(results)}")
    
    for r in results[:3]:
        logger.debug(f"  chunk_id={r.get('chunk_id', '')[:8]}, score={r.get('score')}, source={r.get('source')}")


if __name__ == "__main__":
    print("=" * 60)
    print("Phase 3 Integration Tests")
    print("=" * 60)
    
    test_health_check()
    print()
    
    print("Ingesting Jira...")
    test_ingest_jira_sync()
    print()
    
    print("Ingesting GitHub...")
    test_ingest_github_sync()
    print()
    
    print("Ingesting Slack...")
    test_ingest_slack_sync()
    print()
    
    print("=" * 60)
    print("Verifying Neo4j state...")
    print("=" * 60)
    
    test_neo4j_document_nodes()
    print()
    
    test_neo4j_related_to_edges()
    print()
    
    test_neo4j_event_nodes()
    print()
    
    test_neo4j_next_session_edges()
    print()
    
    test_neo4j_session_has_thread_edges()
    print()
    
    test_graph_expansion()
    print()
    
    test_qdrant_search()
    print()
    
    print("=" * 60)
    print("All Phase 3 tests complete!")
    print("=" * 60)
