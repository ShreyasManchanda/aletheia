import math
import logging
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional

from shared.types import NormalizedChunk
from shared.normalize import normalize_entity

from ingestion.constants import (
    TIER_B_WINDOW_HOURS,
    ENTITY_SCORE_GATE,
    TIER_B_THRESHOLD,
    COMBINED_CAP,
    TEMPORAL_BONUS_LESS_4H,
    TEMPORAL_BONUS_4_24H,
    TEMPORAL_BONUS_24_72H,
    AUTHOR_BONUS_SAME_EMAIL,
    AUTHOR_BONUS_MENTIONED,
    PROJECT_BONUS,
)
from ingestion.entity_extractor import EntityExtractor

logger = logging.getLogger(__name__)


@dataclass
class CrossReferenceResult:
    ref_type: str
    ref_id: str
    ref_source: str
    confidence: float
    reason: str


class Linker:
    def __init__(
        self,
        entity_extractor: EntityExtractor,
        neo4j_client,
    ):
        self.entity_extractor = entity_extractor
        self.neo4j = neo4j_client
    
    def run_tier_a(self, chunk: NormalizedChunk) -> list[CrossReferenceResult]:
        results = []
        
        for ticket_id in chunk.mentioned_ticket_ids:
            if not ticket_id.strip():
                continue
            
            doc = self.neo4j.get_document_by_native_id(ticket_id, "jira")
            if doc:
                ref_result = CrossReferenceResult(
                    ref_type="jira_ticket",
                    ref_id=doc["chunk_id"],
                    ref_source="jira",
                    confidence=1.0,
                    reason=f"Document explicitly references {ticket_id}",
                )
                results.append(ref_result)
                
                self._create_related_to_edge(
                    chunk.chunk_id,
                    doc["chunk_id"],
                    confidence=1.0,
                    signals=["explicit_reference"],
                    pass_num=1,
                    reason=f"Document explicitly references {ticket_id}",
                )
        
        for ref in chunk.mentioned_issue_refs:
            if not ref.strip():
                continue

            doc = self.neo4j.get_github_doc_by_number(ref)

            if doc:
                ref_result = CrossReferenceResult(
                    ref_type="github_reference",
                    ref_id=doc["chunk_id"],
                    ref_source="github",
                    confidence=1.0,
                    reason=f"Document explicitly references #{ref}",
                )
                results.append(ref_result)
                
                self._create_related_to_edge(
                    chunk.chunk_id,
                    doc["chunk_id"],
                    confidence=1.0,
                    signals=["explicit_reference"],
                    pass_num=1,
                    reason=f"Document explicitly references #{ref}",
                )
        
        return results
    
    def _create_related_to_edge(
        self,
        from_chunk_id: str,
        to_chunk_id: str,
        confidence: float,
        signals: list[str],
        pass_num: int,
        reason: str,
        entity_score: float = 0.0,
        time_delta_hours: float = 0.0,
        entity_overlap_count: int = 0,
    ) -> bool:
        properties = {
            "confidence": confidence,
            "signals": signals,
            "pass": pass_num,
            "reason": reason,
            "entity_score": entity_score,
            "time_delta_hours": time_delta_hours,
            "entity_overlap_count": entity_overlap_count,
        }
        
        return self.neo4j.create_relationship(
            from_chunk_id,
            to_chunk_id,
            "RELATED_TO",
            properties,
        )
    
    def compute_idf_weighted_jaccard(
        self,
        entities_a: list[str],
        entities_b: list[str],
    ) -> float:
        if not entities_a or not entities_b:
            return 0.0
        
        set_a = set(entities_a)
        set_b = set(entities_b)
        
        intersection = set_a & set_b
        if not intersection:
            return 0.0
        
        intersection_idf = sum(
            self.entity_extractor.get_idf(e) for e in intersection
        )
        
        union_weighted = (
            sum(self.entity_extractor.get_idf(e) for e in set_a) +
            sum(self.entity_extractor.get_idf(e) for e in set_b) -
            intersection_idf
        )
        
        if union_weighted <= 0:
            return 0.0
        
        jaccard = intersection_idf / union_weighted
        return jaccard
    
    def compute_temporal_bonus(self, time_delta_hours: float) -> float:
        if time_delta_hours < 4:
            return TEMPORAL_BONUS_LESS_4H
        elif time_delta_hours < 24:
            return TEMPORAL_BONUS_4_24H
        elif time_delta_hours < 72:
            return TEMPORAL_BONUS_24_72H
        return 0.0
    
    def compute_author_bonus(
        self,
        chunk_a: NormalizedChunk,
        chunk_b: NormalizedChunk,
    ) -> float:
        bonus = 0.0
        
        if chunk_a.author_email and chunk_b.author_email:
            if chunk_a.author_email.lower() == chunk_b.author_email.lower():
                bonus += AUTHOR_BONUS_SAME_EMAIL
        
        if chunk_a.author_email and chunk_b.author_email:
            if chunk_a.author_email.lower() in chunk_b.text.lower():
                bonus += AUTHOR_BONUS_MENTIONED
            elif chunk_b.author_email.lower() in chunk_a.text.lower():
                bonus += AUTHOR_BONUS_MENTIONED
        
        return bonus
    
    def compute_project_bonus(
        self,
        chunk_a: NormalizedChunk,
        chunk_b: NormalizedChunk,
    ) -> float:
        if chunk_a.project_key and chunk_b.project_key:
            if chunk_a.project_key.lower() == chunk_b.project_key.lower():
                return PROJECT_BONUS
        return 0.0
    
    def run_tier_b(self, chunk: NormalizedChunk, candidate_docs: list[dict]) -> int:
        if not chunk.entities:
            return 0
        
        chunk_entities = [e.normalized_name for e in chunk.entities]
        
        max_idf = max((self.entity_extractor.get_idf(e) for e in chunk_entities), default=0)
        if max_idf < ENTITY_SCORE_GATE:
            return 0
        
        edges_created = 0
        chunk_created_at = chunk.created_at
        
        for doc in candidate_docs:
            doc_chunk_id = doc.get("chunk_id")
            doc_created_at_str = doc.get("created_at")
            doc_source = doc.get("source")
            
            if not doc_chunk_id or doc_chunk_id == chunk.chunk_id:
                continue
            
            if doc_source == chunk.source and doc.get("source_scope") == chunk.source_scope:
                if chunk.source == "slack" and doc_source == "slack":
                    continue
            
            if doc_created_at_str:
                try:
                    doc_created_at = datetime.fromisoformat(doc_created_at_str.replace("Z", "+00:00"))
                    time_delta = abs((chunk_created_at - doc_created_at).total_seconds() / 3600)
                except Exception:
                    time_delta = 0
            else:
                time_delta = 0
            
            if time_delta > TIER_B_WINDOW_HOURS:
                continue
            
            doc_metadata = self.neo4j.get_chunk_metadata(doc_chunk_id)
            if not doc_metadata:
                continue
            
            candidate_entities = self.neo4j.get_chunk_entities(doc_chunk_id)
            
            if not candidate_entities:
                continue
            
            entity_score = self.compute_idf_weighted_jaccard(chunk_entities, candidate_entities)
            
            if entity_score < ENTITY_SCORE_GATE:
                continue
            
            temporal_bonus = self.compute_temporal_bonus(time_delta)
            
            doc_email = doc_metadata.get("author_email", "")
            doc_project = doc_metadata.get("project_key", "")
            author_bonus = 0.0
            if chunk.author_email and doc_email and chunk.author_email.lower() == doc_email.lower():
                author_bonus = AUTHOR_BONUS_SAME_EMAIL
            project_bonus = 0.0
            if chunk.project_key and doc_project and chunk.project_key.lower() == doc_project.lower():
                project_bonus = PROJECT_BONUS
            
            combined = min(entity_score + temporal_bonus + author_bonus + project_bonus, COMBINED_CAP)
            
            if combined >= TIER_B_THRESHOLD:
                overlap_count = len(set(chunk_entities) & set(candidate_entities))
                
                self._create_related_to_edge(
                    chunk.chunk_id,
                    doc_chunk_id,
                    confidence=combined,
                    signals=["entity_similarity", "temporal_proximity"],
                    pass_num=1,
                    reason=f"Tier B: entities overlap ({overlap_count}), within {time_delta:.1f}h",
                    entity_score=entity_score,
                    time_delta_hours=time_delta,
                    entity_overlap_count=overlap_count,
                )
                edges_created += 1
        
        return edges_created
    
    def backfill_tier_b(self) -> int:
        logger.warning(
            "backfill_tier_b() is O(n²) within 72h windows. "
            "Fine for Phase 3 (~100 docs). For production, implement pagination. "
            "See SPEC.md §17 for supernode concerns."
        )
        
        all_docs = self.neo4j.get_all_documents()
        if not all_docs:
            return 0
        
        logger.info(f"Backfilling Tier B for {len(all_docs)} documents")
        
        edges_created = 0
        
        for i, doc_a in enumerate(all_docs):
            chunk_a_id = doc_a.get("chunk_id")
            chunk_a_created_at_str = doc_a.get("created_at")
            chunk_a_entities = self.neo4j.get_chunk_entities(chunk_a_id) if chunk_a_id else []
            
            if not chunk_a_entities:
                continue
            
            for doc_b in all_docs[i + 1:]:
                chunk_b_id = doc_b.get("chunk_id")
                chunk_b_created_at_str = doc_b.get("created_at")
                chunk_b_entities = self.neo4j.get_chunk_entities(chunk_b_id) if chunk_b_id else []
                
                if not chunk_b_entities:
                    continue
                
                try:
                    time_a = datetime.fromisoformat(chunk_a_created_at_str.replace("Z", "+00:00"))
                    time_b = datetime.fromisoformat(chunk_b_created_at_str.replace("Z", "+00:00"))
                    time_delta = abs((time_a - time_b).total_seconds() / 3600)
                except Exception:
                    continue
                
                if time_delta > TIER_B_WINDOW_HOURS:
                    continue
                
                entity_score = self.compute_idf_weighted_jaccard(chunk_a_entities, chunk_b_entities)
                
                if entity_score < ENTITY_SCORE_GATE:
                    continue
                
                temporal_bonus = self.compute_temporal_bonus(time_delta)
                
                author_bonus = 0.0
                email_a = doc_a.get("author_email", "")
                email_b = doc_b.get("author_email", "")
                if email_a and email_b and email_a.lower() == email_b.lower():
                    author_bonus = AUTHOR_BONUS_SAME_EMAIL
                
                project_bonus = 0.0
                project_a = doc_a.get("source_scope", "")
                project_b = doc_b.get("source_scope", "")
                if project_a and project_b and project_a.lower() == project_b.lower():
                    project_bonus = PROJECT_BONUS
                
                combined = min(entity_score + temporal_bonus + author_bonus + project_bonus, COMBINED_CAP)
                
                if combined >= TIER_B_THRESHOLD:
                    overlap_count = len(set(chunk_a_entities) & set(chunk_b_entities))
                    
                    self._create_related_to_edge(
                        chunk_a_id,
                        chunk_b_id,
                        confidence=combined,
                        signals=["entity_similarity", "temporal_proximity"],
                        pass_num=1,
                        reason=f"Tier B backfill: entities overlap ({overlap_count})",
                        entity_score=entity_score,
                        time_delta_hours=time_delta,
                        entity_overlap_count=overlap_count,
                    )
                    edges_created += 1
        
        logger.info(f"Tier B backfill complete: {edges_created} edges created")
        return edges_created
