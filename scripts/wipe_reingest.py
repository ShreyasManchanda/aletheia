import asyncio
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

os.environ.setdefault("ALETHEIA_ENTITIES_YAML", "aletheia-entities.yaml")


async def main():
    from storage.qdrant_client import get_qdrant, COLLECTION_NAME
    from storage.neo4j_client import get_neo4j
    from ingestion.pipeline import run_pipeline
    from ingestion.connectors.slack import SlackConnector
    from ingestion.connectors.jira import JiraConnector
    from ingestion.connectors.github import GitHubConnector

    neo4j = get_neo4j()
    if not neo4j._connected:
        logger.error("Neo4j not connected!")
        sys.exit(1)

    qdrant = get_qdrant()

    # --- WIPE ---
    logger.info("=== Wiping Neo4j ===")
    neo4j._run("MATCH (n) DETACH DELETE n")
    logger.info("Neo4j wiped")

    logger.info("=== Wiping Qdrant ===")
    try:
        qdrant.client.delete_collection(COLLECTION_NAME)
        logger.info(f"Deleted Qdrant collection {COLLECTION_NAME}")
    except Exception as e:
        logger.warning(f"Qdrant delete_collection failed (may not exist): {e}")
    qdrant.ensure_collection()
    logger.info("Qdrant collection recreated")

    neo4j.ensure_index()
    logger.info("Neo4j index ensured")

    all_chunks = 0
    all_edges = 0
    all_events = 0
    all_errors = []

    logger.info("=== Ingesting Jira ===")
    try:
        jira_conn = JiraConnector(project=os.environ.get("JIRA_PROJECT", "KAFKA"))
        jira_chunks = await jira_conn.ingest()
        logger.info(f"Jira connector returned {len(jira_chunks)} chunks")
        if jira_chunks:
            result = run_pipeline(jira_chunks, source="jira")
            all_chunks += len(result.chunk_ids)
            all_edges += result.edges_created
            all_events += result.events_created
            all_errors.extend(result.errors)
            logger.info(f"Jira: {len(result.chunk_ids)} chunks, {result.edges_created} edges, {result.events_created} events")
    except Exception as e:
        logger.error(f"Jira ingestion failed: {e}", exc_info=True)
        all_errors.append(f"Jira: {e}")

    logger.info("=== Ingesting GitHub ===")
    try:
        gh_conn = GitHubConnector(repo=os.environ.get("GITHUB_REPO", "apache/kafka"))
        gh_chunks = await gh_conn.ingest()
        logger.info(f"GitHub connector returned {len(gh_chunks)} chunks")
        if gh_chunks:
            result = run_pipeline(gh_chunks, source="github")
            all_chunks += len(result.chunk_ids)
            all_edges += result.edges_created
            all_events += result.events_created
            all_errors.extend(result.errors)
            logger.info(f"GitHub: {len(result.chunk_ids)} chunks, {result.edges_created} edges, {result.events_created} events")
    except Exception as e:
        logger.error(f"GitHub ingestion failed: {e}", exc_info=True)
        all_errors.append(f"GitHub: {e}")

    logger.info("=== Ingesting Slack ===")
    try:
        slack_conn = SlackConnector()
        slack_chunks = await slack_conn.ingest()
        logger.info(f"Slack connector returned {len(slack_chunks)} chunks")
        if slack_chunks:
            result = run_pipeline(slack_chunks, source="slack")
            all_chunks += len(result.chunk_ids)
            all_edges += result.edges_created
            all_events += result.events_created
            all_errors.extend(result.errors)
            logger.info(f"Slack: {len(result.chunk_ids)} chunks, {result.edges_created} edges, {result.events_created} events")
    except Exception as e:
        logger.error(f"Slack ingestion failed: {e}", exc_info=True)
        all_errors.append(f"Slack: {e}")

    logger.info(f"=== INGESTION COMPLETE ===")
    logger.info(f"Total: {all_chunks} chunks, {all_edges} edges, {all_events} events")
    if all_errors:
        logger.warning(f"Errors ({len(all_errors)}):")
        for e in all_errors[:10]:
            logger.warning(f"  {e}")


if __name__ == "__main__":
    asyncio.run(main())
