from pydantic import BaseModel
from datetime import datetime
from typing import Literal, Optional


class RawDocument(BaseModel):
    source: Literal["slack", "jira", "github"]
    source_native_id: str
    text: str
    author_email: str
    created_at: datetime
    metadata: dict


class CrossReference(BaseModel):
    ref_type: Literal["jira_ticket", "github_issue", "github_pr"]
    ref_id: str
    source: Literal["explicit", "closing_keyword", "text_reference"]


class EntityMention(BaseModel):
    name: str
    normalized_name: str
    entity_source: Literal["admin_service", "admin_project", "spacy"]


class NormalizedChunk(BaseModel):
    chunk_id: str
    source: Literal["slack", "jira", "github"]
    source_doc_id: str
    source_native_id: str
    chunk_index: int
    version: int = 1
    superseded: bool = False
    text: str
    text_hash: str
    author_email: str
    project_key: str
    created_at: datetime
    mentioned_ticket_ids: list[str] = []
    mentioned_issue_refs: list[str] = []
    entities: list[EntityMention] = []
    source_scope: str
    source_scope_name: str
    metadata: dict = {}
    qdrant_id: str = ""

    class Config:
        extra = "forbid"
