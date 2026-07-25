import asyncio
import json
import os
from datetime import datetime
from typing import AsyncIterator

import requests

from shared.patterns import JIRA_TICKET_PATTERN
from shared.types import RawDocument, NormalizedChunk
from ingestion.connectors.base import BaseConnector
from ingestion.normalizer import normalize
from ingestion.chunker import chunk


APACHE_JIRA_URL = "https://issues.apache.org/jira/rest/api/2"

DEMO_MODE = os.environ.get("DEMO_MODE", "false").lower() == "true"
MOCK_JIRA_PATH = os.environ.get("MOCK_JIRA_PATH", "data/mock/jira/kafka_tickets.json")


class JiraConnector(BaseConnector):
    def __init__(self, project: str = "KAFKA", max_results: int = 10):
        self.project = project
        self.max_results = max_results
        self.demo_mode = DEMO_MODE

    async def bulk_pull(self, since: datetime | None = None) -> AsyncIterator[RawDocument]:
        if self.demo_mode:
            with open(MOCK_JIRA_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for issue in data.get("issues", []):
                yield self._parse_mock_issue(issue)
            return

        jql = f"project={self.project}"
        if since:
            jql += f" AND updated >= '{since.strftime('%Y-%m-%d')}'"
        
        url = f"{APACHE_JIRA_URL}/search?jql={jql}&maxResults={self.max_results}"
        
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: requests.get(url, timeout=30)
        )
        response.raise_for_status()
        
        data = response.json()
        
        for issue in data.get("issues", []):
            raw_doc = self._parse_issue(issue)
            yield raw_doc
    
    def _parse_issue(self, issue: dict) -> RawDocument:
        key = issue.get("key", "")
        fields = issue.get("fields", {})
        
        summary = fields.get("summary", "")
        description = fields.get("description", "") or ""
        status = fields.get("status", {}).get("name", "")
        priority = fields.get("priority", {}).get("name", "")
        issuetype = fields.get("issuetype", {}).get("name", "")
        
        creator = fields.get("creator", {}) or {}
        author_email = creator.get("emailAddress", "unknown@apache.org")
        
        created_str = fields.get("created", "")
        if created_str:
            created_at = datetime.fromisoformat(created_str.replace("+0000", "+00:00"))
        else:
            created_at = datetime.utcnow()
        
        comments = []
        for c in fields.get("comment", {}).get("comments", []):
            author = c.get("author", {}).get("displayName", "unknown")
            body = c.get("body", "")
            created = c.get("created", "")
            comments.append(f"[{created}] {author}: {body}")
        
        text_parts = [f"[{key}] {summary}"]
        if description:
            text_parts.append(f"Description: {description}")
        if status:
            text_parts.append(f"Status: {status}")
        if priority:
            text_parts.append(f"Priority: {priority}")
        if issuetype:
            text_parts.append(f"Type: {issuetype}")
        if comments:
            text_parts.append("Comments:")
            text_parts.extend(comments)
        
        text = "\n\n".join(text_parts)
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        
        return RawDocument(
            source="jira",
            source_native_id=key,
            text=text,
            author_email=author_email,
            created_at=created_at,
            metadata={
                "project_key": self.project,
                "source_scope": self.project,
                "source_scope_name": self.project,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": [],
                "status": status,
                "priority": priority,
                "issuetype": issuetype,
            }
        )
    
    def _parse_mock_issue(self, issue: dict) -> RawDocument:
        key = issue.get("key", "")
        summary = issue.get("summary", "")
        description = issue.get("description", "") or ""
        status = issue.get("status", "")
        priority = issue.get("priority", "")
        issuetype = issue.get("issuetype", "")
        author_email = issue.get("author_email", "unknown@apache.org")

        created_str = issue.get("created", "")
        if created_str:
            created_at = datetime.fromisoformat(created_str.replace("+0000", "+00:00"))
        else:
            created_at = datetime.utcnow()

        comments = []
        for c in issue.get("comments", []):
            author = c.get("author", "unknown")
            body = c.get("body", "")
            created = c.get("created", "")
            comments.append(f"[{created}] {author}: {body}")

        text_parts = [f"[{key}] {summary}"]
        if description:
            text_parts.append(f"Description: {description}")
        if status:
            text_parts.append(f"Status: {status}")
        if priority:
            text_parts.append(f"Priority: {priority}")
        if issuetype:
            text_parts.append(f"Type: {issuetype}")
        if comments:
            text_parts.append("Comments:")
            text_parts.extend(comments)

        text = "\n\n".join(text_parts)

        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]

        return RawDocument(
            source="jira",
            source_native_id=key,
            text=text,
            author_email=author_email,
            created_at=created_at,
            metadata={
                "project_key": self.project,
                "source_scope": self.project,
                "source_scope_name": self.project,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": [],
                "status": status,
                "priority": priority,
                "issuetype": issuetype,
            }
        )

    async def normalize(self, raw: RawDocument) -> NormalizedChunk:
        return normalize(raw)
    
    async def ingest(self) -> list[NormalizedChunk]:
        chunks = []
        async for raw_doc in self.bulk_pull():
            normalized = await self.normalize(raw_doc)
            chunks.extend(chunk(normalized))
        return chunks
