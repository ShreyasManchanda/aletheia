import asyncio
import os
from datetime import datetime
from typing import AsyncIterator

import httpx

from shared.patterns import GITHUB_CLOSING_PATTERN, GITHUB_REF_PATTERN, JIRA_TICKET_PATTERN
from shared.types import RawDocument, NormalizedChunk
from ingestion.connectors.base import BaseConnector
from ingestion.normalizer import normalize
from ingestion.chunker import chunk


GITHUB_API_URL = "https://api.github.com"


class GitHubConnector(BaseConnector):
    def __init__(self, repo: str = "apache/kafka", max_results: int = 20):
        self.repo = repo
        self.max_results = max_results
        self.token = os.environ.get("GITHUB_TOKEN", "")
    
    def _get_headers(self) -> dict:
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "Aletheia/1.0",
        }
        if self.token:
            headers["Authorization"] = f"token {self.token}"
        return headers
    
    async def bulk_pull(self, since: datetime | None = None) -> AsyncIterator[RawDocument]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            async for raw_doc in self._pull_prs(client):
                yield raw_doc

            async for raw_doc in self._pull_issues(client):
                yield raw_doc

            async for raw_doc in self._pull_specific_pr(client, 22517):
                yield raw_doc

    async def _pull_specific_pr(
        self, client: httpx.AsyncClient, pr_number: int
    ) -> AsyncIterator[RawDocument]:
        url = f"{GITHUB_API_URL}/repos/{self.repo}/pulls/{pr_number}"
        try:
            response = await client.get(url, headers=self._get_headers())
        except Exception as e:
            logger.warning(f"Failed to fetch PR #{pr_number}: {e}")
            return

        if response.status_code != 200:
            logger.warning(f"PR #{pr_number} not found (status {response.status_code})")
            return

        pr = response.json()
        yield self._parse_pr(pr)

        commits_url = pr.get("commits_url")
        if commits_url:
            async for raw_doc in self._pull_commits_for_pr(client, commits_url, pr_number):
                yield raw_doc
    
    async def _pull_prs(self, client: httpx.AsyncClient) -> AsyncIterator[RawDocument]:
        url = f"{GITHUB_API_URL}/repos/{self.repo}/pulls"
        params = {"state": "all", "per_page": self.max_results}
        
        response = await client.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        prs = response.json()
        
        for pr in prs:
            yield self._parse_pr(pr)
            
            commits_url = pr.get("commits_url")
            if commits_url:
                async for raw_doc in self._pull_commits_for_pr(client, commits_url, pr.get("number")):
                    yield raw_doc
    
    async def _pull_commits_for_pr(
        self, client: httpx.AsyncClient, commits_url: str, pr_number: int
    ) -> AsyncIterator[RawDocument]:
        response = await client.get(commits_url, headers=self._get_headers())
        response.raise_for_status()
        
        commits = response.json()
        
        for commit in commits:
            yield self._parse_commit(commit, pr_number)
    
    async def _pull_issues(self, client: httpx.AsyncClient) -> AsyncIterator[RawDocument]:
        url = f"{GITHUB_API_URL}/repos/{self.repo}/issues"
        params = {"state": "all", "per_page": self.max_results}
        
        response = await client.get(url, headers=self._get_headers(), params=params)
        response.raise_for_status()
        
        issues = response.json()
        
        for issue in issues:
            if "pull_request" in issue:
                continue
            yield self._parse_issue(issue)
    
    def _parse_pr(self, pr: dict) -> RawDocument:
        number = pr.get("number", 0)
        title = pr.get("title", "")
        body = pr.get("body", "") or ""
        state = pr.get("state", "")
        user = pr.get("user", {}) or {}
        author_login = user.get("login", "unknown")
        
        created_at_str = pr.get("created_at", "")
        if created_at_str:
            created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
        else:
            created_at = datetime.utcnow()
        
        merged_at = pr.get("merged_at")
        
        head = pr.get("head", {}) or {}
        branch = head.get("ref", "")
        
        text_parts = [f"[PR #{number}] {title}"]
        if body:
            text_parts.append(f"Description: {body}")
        if state:
            text_parts.append(f"Status: {state}")
        if branch:
            text_parts.append(f"Branch: {branch}")
        
        text = "\n\n".join(text_parts)
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        mentioned_issues = [m.group(1) for m in GITHUB_CLOSING_PATTERN.finditer(text)]
        mentioned_issues.extend([m.group(1) for m in GITHUB_REF_PATTERN.finditer(text)])
        
        return RawDocument(
            source="github",
            source_native_id=f"{self.repo}_pr_{number}",
            text=text,
            author_email=f"{author_login}@github.com",
            created_at=created_at,
            metadata={
                "project_key": self.repo,
                "source_scope": self.repo,
                "source_scope_name": self.repo,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": mentioned_issues,
                "doc_type": "pr",
                "pr_number": number,
                "state": state,
                "branch": branch,
                "merged_at": merged_at,
            }
        )
    
    def _parse_commit(self, commit: dict, pr_number: int) -> RawDocument:
        sha = commit.get("sha", "")[:12] if commit.get("sha") else "unknown"
        message = commit.get("commit", {}).get("message", "")
        author = commit.get("commit", {}).get("author", {}) or {}
        author_email = author.get("email", "unknown@github.com")
        
        authored_date_str = author.get("date", "")
        if authored_date_str:
            created_at = datetime.fromisoformat(authored_date_str.replace("Z", "+00:00"))
        else:
            created_at = datetime.utcnow()
        
        message_preview = message.split("\n")[0][:100] if message else ""
        
        text_parts = [f"[Commit {sha}]"]
        if message:
            text_parts.append(f"Message: {message}")
        if pr_number:
            text_parts.append(f"PR: #{pr_number}")
        
        text = "\n\n".join(text_parts)
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        mentioned_issues = [m.group(1) for m in GITHUB_CLOSING_PATTERN.finditer(text)]
        mentioned_issues.extend([m.group(1) for m in GITHUB_REF_PATTERN.finditer(text)])
        
        return RawDocument(
            source="github",
            source_native_id=f"{self.repo}_commit_{sha}",
            text=text,
            author_email=author_email.lower(),
            created_at=created_at,
            metadata={
                "project_key": self.repo,
                "source_scope": self.repo,
                "source_scope_name": self.repo,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": mentioned_issues,
                "doc_type": "commit",
                "commit_sha": sha,
                "pr_number": pr_number,
                "message_preview": message_preview,
            }
        )
    
    def _parse_issue(self, issue: dict) -> RawDocument:
        number = issue.get("number", 0)
        title = issue.get("title", "")
        body = issue.get("body", "") or ""
        state = issue.get("state", "")
        user = issue.get("user", {}) or {}
        author_login = user.get("login", "unknown")
        
        created_at_str = issue.get("created_at", "")
        if created_at_str:
            created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
        else:
            created_at = datetime.utcnow()
        
        text_parts = [f"[Issue #{number}] {title}"]
        if body:
            text_parts.append(f"Description: {body}")
        if state:
            text_parts.append(f"Status: {state}")
        
        text = "\n\n".join(text_parts)
        
        mentioned_tickets = [m.group(1) for m in JIRA_TICKET_PATTERN.finditer(text)]
        mentioned_issues = [m.group(1) for m in GITHUB_CLOSING_PATTERN.finditer(text)]
        mentioned_issues.extend([m.group(1) for m in GITHUB_REF_PATTERN.finditer(text)])
        
        return RawDocument(
            source="github",
            source_native_id=f"{self.repo}_issue_{number}",
            text=text,
            author_email=f"{author_login}@github.com",
            created_at=created_at,
            metadata={
                "project_key": self.repo,
                "source_scope": self.repo,
                "source_scope_name": self.repo,
                "mentioned_ticket_ids": mentioned_tickets,
                "mentioned_issue_refs": mentioned_issues,
                "doc_type": "issue",
                "issue_number": number,
                "state": state,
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
