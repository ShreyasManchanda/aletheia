"""NormalizedChunk contract — 19 fields, source-specific normalisation."""
from datetime import datetime, timezone

from shared.types import NormalizedChunk, RawDocument
from ingestion.normalizer import normalize


REQUIRED_FIELDS = [
    "chunk_id",
    "source",
    "source_doc_id",
    "source_native_id",
    "chunk_index",
    "version",
    "superseded",
    "text",
    "text_hash",
    "author_email",
    "project_key",
    "created_at",
    "mentioned_ticket_ids",
    "mentioned_issue_refs",
    "entities",
    "source_scope",
    "source_scope_name",
    "metadata",
    "qdrant_id",
]


def _raw(**overrides) -> RawDocument:
    base = dict(
        source="jira",
        source_native_id="KAFKA-1",
        text="Broker config for share session",
        author_email="Dev@Example.COM",
        created_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
        metadata={
            "project_key": "KAFKA",
            "source_scope": "KAFKA",
            "source_scope_name": "KAFKA",
            "mentioned_ticket_ids": ["KAFKA-2"],
            "mentioned_issue_refs": ["42"],
        },
    )
    base.update(overrides)
    return RawDocument(**base)


def test_normalized_chunk_has_nineteen_fields():
    assert len(NormalizedChunk.model_fields) == 19
    for name in REQUIRED_FIELDS:
        assert name in NormalizedChunk.model_fields


def test_normalize_jira_produces_full_chunk():
    chunk = normalize(_raw())
    assert isinstance(chunk, NormalizedChunk)
    assert chunk.source == "jira"
    assert chunk.source_native_id == "KAFKA-1"
    assert chunk.author_email == "dev@example.com"
    assert chunk.project_key == "KAFKA"
    assert chunk.source_scope == "KAFKA"
    assert "KAFKA-2" in chunk.mentioned_ticket_ids
    assert chunk.text_hash
    assert chunk.chunk_id
    for name in REQUIRED_FIELDS:
        assert hasattr(chunk, name)


def test_normalize_slack_session():
    chunk = normalize(
        _raw(
            source="slack",
            source_native_id="Cincidents_123.456",
            metadata={
                "project_key": "",
                "source_scope": "Cincidents",
                "source_scope_name": "#incidents",
                "mentioned_ticket_ids": ["KAFKA-9"],
                "mentioned_issue_refs": [],
            },
        )
    )
    assert chunk.source == "slack"
    assert chunk.source_scope == "Cincidents"
    assert chunk.mentioned_ticket_ids == ["KAFKA-9"]


def test_normalize_github_issue():
    chunk = normalize(
        _raw(
            source="github",
            source_native_id="apache/kafka#1",
            metadata={
                "project_key": "kafka",
                "source_scope": "apache/kafka",
                "source_scope_name": "apache/kafka",
                "mentioned_ticket_ids": [],
                "mentioned_issue_refs": ["1"],
            },
        )
    )
    assert chunk.source == "github"
    assert chunk.source_scope == "apache/kafka"
    assert chunk.mentioned_issue_refs == ["1"]
