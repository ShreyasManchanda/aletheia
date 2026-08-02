import os
import logging
from typing import Any, Optional
from uuid import uuid4

from neo4j import GraphDatabase

from shared.types import NormalizedChunk, EntityMention
from shared.constants import DEGREE_CAP

logger = logging.getLogger(__name__)


class AletheiaNeo4j:
    def __init__(
        self,
        uri: str | None = None,
        user: str | None = None,
        password: str | None = None,
    ):
        self.uri = uri or os.environ.get("NEO4J_URL", "bolt://localhost:7687")
        self.user = user or os.environ.get("NEO4J_USER", "neo4j")
        self.password = password or os.environ.get("NEO4J_PASSWORD", "aletheia_password")
        
        self._driver = None
        self._connected = False
        
        try:
            self._driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password),
            )
            self._connected = True
            logger.info(f"Neo4j driver initialized: {self.uri}")
        except Exception as e:
            logger.warning(f"Neo4j connection failed: {e}. Linking disabled.")
            self._connected = False
    
    def close(self) -> None:
        if self._driver:
            self._driver.close()
            self._driver = None
            self._connected = False
    
    def _run(self, query: str, parameters: dict | None = None) -> list[dict]:
        if not self._connected or not self._driver:
            return []
        
        try:
            with self._driver.session() as session:
                result = session.run(query, parameters or {})
                return [dict(record) for record in result]
        except Exception as e:
            logger.error(f"Neo4j query error: {e}")
            return []
    
    def health_check(self) -> bool:
        if not self._connected or not self._driver:
            return False
        try:
            result = self._run("RETURN 1 AS test")
            return len(result) > 0
        except Exception:
            return False
    
    def ensure_index(self) -> bool:
        queries = [
            "CREATE INDEX chunk_id IF NOT EXISTS FOR (d:Document) ON (d.chunk_id)",
            "CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.normalized_name)",
        ]
        try:
            for q in queries:
                self._run(q)
            logger.info("Neo4j indexes ensured (chunk_id, entity_name)")
            return True
        except Exception as e:
            logger.error(f"Failed to create index: {e}")
            return False
    
    def _get_subtype_label(self, chunk: NormalizedChunk) -> str:
        if chunk.source == "slack":
            doc_type = chunk.metadata.get("doc_type", "session")
            if doc_type == "bot":
                return "SlackBotMessage"
            elif doc_type == "thread":
                return "SlackThread"
            else:
                return "SlackSession"
        elif chunk.source == "jira":
            return "JiraTicket"
        elif chunk.source == "github":
            gh_type = chunk.metadata.get("doc_type", "pr")
            if gh_type == "commit":
                return "GitHubCommit"
            elif gh_type == "issue":
                return "GitHubIssue"
            else:
                return "GitHubPR"
        return "Document"
    
    def create_document_node(self, chunk: NormalizedChunk) -> bool:
        subtype = self._get_subtype_label(chunk)
        
        properties = {
            "chunk_id": chunk.chunk_id,
            "source": chunk.source,
            "source_native_id": chunk.source_native_id,
            "source_scope": chunk.source_scope,
            "qdrant_id": chunk.qdrant_id or "",
            "created_at": chunk.created_at.isoformat(),
            "superseded": chunk.superseded,
            "author_email": chunk.author_email,
        }
        
        subtype_props = self._build_subtype_properties(chunk)
        properties.update(subtype_props)
        
        query = f"""
        MERGE (d:Document {{chunk_id: $chunk_id}})
        SET d += $props
        SET d:{subtype}
        """
        
        try:
            self._run(query, {"chunk_id": chunk.chunk_id, "props": properties})
            return True
        except Exception as e:
            logger.error(f"Failed to create document node: {e}")
            return False
    
    def create_entity_mentions(self, chunk_id: str, entities: list[EntityMention]) -> bool:
        if not entities:
            return True
        
        query = """
        MATCH (d:Document {chunk_id: $chunk_id})
        UNWIND $entities AS entity
        MERGE (e:Entity {normalized_name: entity.normalized_name})
        ON CREATE SET e.name = entity.name, e.entity_source = entity.entity_source
        MERGE (d)-[:MENTIONS]->(e)
        """
        
        entity_data = [
            {
                "normalized_name": e.normalized_name,
                "name": e.name,
                "entity_source": e.entity_source,
            }
            for e in entities
        ]
        
        try:
            self._run(query, {"chunk_id": chunk_id, "entities": entity_data})
            return True
        except Exception as e:
            logger.error(f"Failed to create entity mentions: {e}")
            return False
    
    def _build_subtype_properties(self, chunk: NormalizedChunk) -> dict:
        props = {}
        
        if chunk.source == "slack":
            doc_type = chunk.metadata.get("doc_type", "session")
            if doc_type == "session":
                props["channel_id"] = chunk.source_scope
                props["message_count"] = chunk.metadata.get("message_count", 1)
                props["session_window_minutes"] = chunk.metadata.get("session_window_minutes", 0)
            elif doc_type == "thread":
                props["channel_id"] = chunk.source_scope
                props["thread_ts"] = chunk.metadata.get("thread_ts", "")
                props["reply_count"] = chunk.metadata.get("reply_count", 0)
            elif doc_type == "bot":
                props["channel_id"] = chunk.source_scope
                props["bot_name"] = chunk.metadata.get("bot_name", "unknown")
        
        elif chunk.source == "jira":
            props["ticket_key"] = chunk.source_native_id
            props["status"] = chunk.metadata.get("status", "")
            props["priority"] = chunk.metadata.get("priority", "")
        
        elif chunk.source == "github":
            gh_type = chunk.metadata.get("doc_type", "pr")
            props["repo"] = chunk.source_scope
            if gh_type == "pr":
                props["pr_number"] = chunk.metadata.get("number", 0)
                props["state"] = chunk.metadata.get("state", "")
            elif gh_type == "commit":
                props["commit_sha"] = chunk.source_native_id
                props["branch"] = chunk.metadata.get("branch", "")
            elif gh_type == "issue":
                props["issue_number"] = chunk.metadata.get("number", 0)
                props["state"] = chunk.metadata.get("state", "")
        
        return props
    
    def create_relationship(
        self,
        from_chunk_id: str,
        to_chunk_id: str,
        rel_type: str,
        properties: dict | None = None,
    ) -> bool:
        query = f"""
        MATCH (a:Document {{chunk_id: $from_id}})
        MATCH (b:Document {{chunk_id: $to_id}})
        MERGE (a)-[r:{rel_type}]->(b)
        SET r += $props
        """
        
        try:
            self._run(query, {
                "from_id": from_chunk_id,
                "to_id": to_chunk_id,
                "props": properties or {},
            })
            return True
        except Exception as e:
            logger.error(f"Failed to create relationship: {e}")
            return False
    
    def document_exists(self, source_native_id: str, source: str) -> bool:
        query = """
        MATCH (d:Document {source_native_id: $id, source: $source})
        RETURN count(d) AS count
        """
        try:
            result = self._run(query, {"id": source_native_id, "source": source})
            return len(result) > 0 and result[0].get("count", 0) > 0
        except Exception:
            return False
    
    def get_github_doc_by_number(self, number: str) -> dict | None:
        query = """
        MATCH (d:Document)
        WHERE d.source = 'github'
          AND (d.source_native_id ENDS WITH '_pr_' + $num
               OR d.source_native_id ENDS WITH '_issue_' + $num)
        RETURN d.chunk_id AS chunk_id, d.source AS source, d.created_at AS created_at
        LIMIT 1
        """
        try:
            result = self._run(query, {"num": number})
            return result[0] if result else None
        except Exception as e:
            logger.error(f"Failed to get github doc by number: {e}")
            return None

    def get_document_by_native_id(self, source_native_id: str, source: str) -> dict | None:
        query = """
        MATCH (d:Document {source_native_id: $id, source: $source})
        RETURN d.chunk_id AS chunk_id, d.source AS source, d.created_at AS created_at
        LIMIT 1
        """
        try:
            result = self._run(query, {"id": source_native_id, "source": source})
            return result[0] if result else None
        except Exception:
            return None
    
    def get_documents_in_window(
        self,
        hours: int,
        exclude_chunk_id: str | None = None,
        reference_time: str | None = None,
    ) -> list[dict]:
        if reference_time:
            time_filter = f"d.created_at >= datetime($ref) - duration({{hours: $hours}}) AND d.created_at <= datetime($ref) + duration({{hours: $hours}})"
            params = {"hours": hours, "ref": reference_time}
        else:
            time_filter = f"d.created_at >= datetime() - duration({{hours: $hours}})"
            params = {"hours": hours}
        
        if exclude_chunk_id:
            time_filter += " AND d.chunk_id <> $exclude"
            params["exclude"] = exclude_chunk_id
        
        query = f"""
        MATCH (d:Document)
        WHERE {time_filter}
        RETURN d.chunk_id AS chunk_id, d.source AS source, d.created_at AS created_at,
               d.source_scope AS source_scope
        """
        
        try:
            return self._run(query, params)
        except Exception:
            return []
    
    def get_all_documents(self) -> list[dict]:
        query = """
        MATCH (d:Document)
        RETURN d.chunk_id AS chunk_id, d.source AS source, d.created_at AS created_at,
               d.source_native_id AS source_native_id, d.source_scope AS source_scope,
               d.author_email AS author_email
        """
        try:
            return self._run(query)
        except Exception:
            return []
    
    def get_event_by_document_id(self, chunk_id: str) -> dict | None:
        query = """
        MATCH (e:Event)<-[:PART_OF]-(d:Document {chunk_id: $chunk_id})
        RETURN e.id AS event_id, e.title AS title, e.status AS status
        LIMIT 1
        """
        try:
            result = self._run(query, {"chunk_id": chunk_id})
            return result[0] if result else None
        except Exception:
            return None
    
    def create_event_node(
        self,
        primary_entities: list[str],
        sources: list[str],
        started_at: str,
    ) -> str | None:
        event_id = str(uuid4())
        
        query = """
        CREATE (e:Event {
            id: $id,
            title: 'Untitled Event',
            started_at: $started_at,
            resolved_at: null,
            status: 'unknown',
            primary_entities: $entities,
            sources: $sources
        })
        RETURN e.id AS id
        """
        
        try:
            result = self._run(query, {
                "id": event_id,
                "started_at": started_at,
                "entities": primary_entities,
                "sources": sources,
            })
            return result[0]["id"] if result else None
        except Exception as e:
            logger.error(f"Failed to create event node: {e}")
            return None
    
    def create_part_of_edge(self, chunk_id: str, event_id: str) -> bool:
        query = """
        MATCH (d:Document {chunk_id: $chunk_id})
        MATCH (e:Event {id: $event_id})
        MERGE (d)-[:PART_OF]->(e)
        """
        try:
            self._run(query, {"chunk_id": chunk_id, "event_id": event_id})
            return True
        except Exception as e:
            logger.error(f"Failed to create PART_OF edge: {e}")
            return False
    
    def update_event_title(self, event_id: str, title: str) -> bool:
        query = """
        MATCH (e:Event {id: $event_id})
        SET e.title = $title
        """
        try:
            self._run(query, {"event_id": event_id, "title": title})
            return True
        except Exception as e:
            logger.error(f"Failed to update event title: {e}")
            return False
    
    def update_document_qdrant_id(self, chunk_id: str, qdrant_id: str) -> bool:
        query = """
        MATCH (d:Document {chunk_id: $chunk_id})
        SET d.qdrant_id = $qdrant_id
        """
        try:
            self._run(query, {"chunk_id": chunk_id, "qdrant_id": qdrant_id})
            return True
        except Exception as e:
            logger.error(f"Failed to update qdrant_id: {e}")
            return False
    
    def get_slack_session_chunks(self, channel: str) -> list[dict]:
        query = """
        MATCH (d:SlackSession)
        WHERE d.source_scope = $channel
        RETURN d.chunk_id AS chunk_id, d.created_at AS created_at, d.source_native_id AS source_native_id,
               d.message_count AS message_count
        ORDER BY d.created_at ASC
        """
        try:
            return self._run(query, {"channel": channel})
        except Exception:
            return []
    
    def get_all_slack_sessions(self) -> list[dict]:
        query = """
        MATCH (d:SlackSession)
        RETURN d.chunk_id AS chunk_id, d.created_at AS created_at, d.source_scope AS channel,
               d.source_native_id AS source_native_id, d.message_count AS message_count,
               d.session_window_minutes AS session_window_minutes
        ORDER BY d.source_scope, d.created_at
        """
        try:
            return self._run(query)
        except Exception:
            return []
    
    def get_thread_chunks(self) -> list[dict]:
        query = """
        MATCH (d:SlackThread)
        RETURN d.chunk_id AS chunk_id, d.thread_ts AS thread_ts, d.source_scope AS channel
        """
        try:
            return self._run(query)
        except Exception:
            return []
    
    def get_chunk_entities(self, chunk_id: str) -> list[str]:
        query = f"""
        MATCH (d:Document {{chunk_id: $chunk_id}})-[r:MENTIONS]->(e:Entity)
        RETURN e.normalized_name AS entity
        LIMIT {DEGREE_CAP}
        """
        try:
            result = self._run(query, {"chunk_id": chunk_id})
            return [r["entity"] for r in result]
        except Exception:
            return []
    
    def get_chunk_metadata(self, chunk_id: str) -> dict | None:
        query = """
        MATCH (d:Document {chunk_id: $chunk_id})
        RETURN d.chunk_id AS chunk_id, d.source AS source, d.source_native_id AS source_native_id,
               d.source_scope AS source_scope, d.created_at AS created_at, d.qdrant_id AS qdrant_id,
               d.author_email AS author_email
        """
        try:
            result = self._run(query, {"chunk_id": chunk_id})
            return result[0] if result else None
        except Exception:
            return None
    
    def get_neighbors(self, chunk_id: str, max_hops: int = 1) -> list[dict]:
        capped_hops = min(max_hops, 2)
        query = f"""
        MATCH (d:Document {{chunk_id: $chunk_id}})-[r:RELATED_TO*1..{capped_hops}]-(neighbor:Document)
        WITH neighbor, r
        LIMIT {DEGREE_CAP}
        RETURN neighbor.chunk_id AS chunk_id, neighbor.source AS source,
               neighbor.source_scope AS source_scope
        """
        try:
            return self._run(query, {"chunk_id": chunk_id})
        except Exception:
            return []
    
    def create_pass2_relationship(
        self,
        from_chunk_id: str,
        to_chunk_id: str,
        confidence: float,
        signals: list[str],
        reason: str,
    ) -> bool:
        query = """
        MATCH (a:Document {chunk_id: $from_id})
        MATCH (b:Document {chunk_id: $to_id})
        MERGE (a)-[r:RELATED_TO]->(b)
        SET r.confidence = CASE
            WHEN r.confidence IS NULL THEN $confidence
            WHEN $confidence > r.confidence THEN $confidence
            ELSE r.confidence
        END,
        r.pass = CASE WHEN r.pass IS NULL THEN 2 ELSE r.pass END,
        r.signals = CASE WHEN r.signals IS NULL THEN $signals ELSE r.signals END,
        r.reason = CASE WHEN r.reason IS NULL THEN $reason ELSE r.reason END
        """
        try:
            self._run(query, {
                "from_id": from_chunk_id,
                "to_id": to_chunk_id,
                "confidence": confidence,
                "signals": signals,
                "reason": reason,
            })
            return True
        except Exception as e:
            logger.error(f"Failed to create Pass 2 relationship: {e}")
            return False


_neo4j_instance: AletheiaNeo4j | None = None


def get_neo4j() -> AletheiaNeo4j:
    global _neo4j_instance
    if _neo4j_instance is None:
        _neo4j_instance = AletheiaNeo4j()
    return _neo4j_instance
