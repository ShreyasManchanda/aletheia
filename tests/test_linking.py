"""Pass 1 linking — Tier A / Tier B / stop-word filter (mocked Neo4j, no live graph writes)."""
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

from shared.types import EntityMention, NormalizedChunk
from shared.stop_words import ENGINEERING_STOP_WORDS
from ingestion.linker import Linker
from ingestion.constants import TIER_B_THRESHOLD


def _chunk(**overrides) -> NormalizedChunk:
    base = dict(
        chunk_id="chunk-a",
        source="slack",
        source_doc_id="sess-1",
        source_native_id="sess-1",
        chunk_index=0,
        text="Discussing KAFKA-1234 broker fix",
        text_hash="abc",
        author_email="dev@example.com",
        project_key="KAFKA",
        created_at=datetime.now(timezone.utc),
        mentioned_ticket_ids=["KAFKA-1234"],
        mentioned_issue_refs=[],
        entities=[],
        source_scope="Cincidents",
        source_scope_name="#incidents",
        metadata={},
        qdrant_id="",
    )
    base.update(overrides)
    return NormalizedChunk(**base)


def test_tier_a_creates_related_to_at_confidence_1():
    neo4j = MagicMock()
    neo4j.get_document_by_native_id.return_value = {"chunk_id": "jira-chunk-1"}
    neo4j.create_relationship.return_value = True
    extractor = MagicMock()
    linker = Linker(extractor, neo4j)

    results = linker.run_tier_a(_chunk())

    assert len(results) == 1
    assert results[0].confidence == 1.0
    assert results[0].ref_type == "jira_ticket"
    neo4j.create_relationship.assert_called()
    args = neo4j.create_relationship.call_args[0]
    props = args[3]
    assert props["confidence"] == 1.0
    assert "explicit_reference" in props["signals"]


def test_tier_b_creates_edge_above_threshold():
    neo4j = MagicMock()
    neo4j.get_chunk_metadata.return_value = {
        "author_email": "dev@example.com",
        "project_key": "KAFKA",
    }
    neo4j.get_chunk_entities.return_value = ["kafka", "broker"]
    neo4j.create_relationship.return_value = True

    extractor = MagicMock()
    extractor.get_idf.return_value = 2.0

    linker = Linker(extractor, neo4j)
    now = datetime.now(timezone.utc)
    chunk = _chunk(
        mentioned_ticket_ids=[],
        entities=[
            EntityMention(name="Kafka", normalized_name="kafka", entity_source="admin_service"),
            EntityMention(name="Broker", normalized_name="broker", entity_source="spacy"),
        ],
        created_at=now,
    )
    candidates = [
        {
            "chunk_id": "chunk-b",
            "source": "jira",
            "source_scope": "KAFKA",
            "created_at": (now - timedelta(hours=1)).isoformat(),
        }
    ]

    edges = linker.run_tier_b(chunk, candidates)
    assert edges >= 1
    props = neo4j.create_relationship.call_args[0][3]
    assert props["confidence"] >= TIER_B_THRESHOLD
    assert "entity_similarity" in props["signals"]


def test_stop_words_exclude_generic_engineering_terms():
    for term in ("deploy", "fix", "bug", "error"):
        assert term in ENGINEERING_STOP_WORDS

    # Admin-path extract without spaCy: stop words must not appear as entities
    from ingestion.entity_extractor import EntityExtractor

    EntityExtractor._instance = None  # reset singleton for isolated test
    extractor = EntityExtractor()
    EntityExtractor._instance = extractor
    # Force spaCy off so we only exercise stop-word + admin path
    extractor._spacy_available = False
    extractor._nlp = None
    # Inject a fake admin entity that is a stop word — extract must still filter via spaCy path;
    # for admin path, stop words can match YAML; assert spaCy-disabled extract on stop-word-only text
    mentions = extractor.extract(
        "Please deploy the fix for this bug and error in prod",
        source_doc_id="doc-stop",
    )
    names = {m.normalized_name for m in mentions}
    for term in ("deploy", "fix", "bug", "error"):
        assert term not in names
