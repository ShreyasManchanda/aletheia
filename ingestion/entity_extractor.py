import os
import logging
from typing import Optional
from pathlib import Path

import yaml

from shared.types import EntityMention
from shared.normalize import normalize_entity
from shared.stop_words import ENGINEERING_STOP_WORDS
from ingestion.constants import ADMIN_ENTITY_IDF_FLOOR, TOP_ENTITIES_PER_DOC

logger = logging.getLogger(__name__)


class EntityExtractor:
    _instance: Optional["EntityExtractor"] = None
    
    def __new__(cls, yaml_path: str | None = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, yaml_path: str | None = None):
        if self._initialized:
            return
        
        self.yaml_path = yaml_path or os.environ.get(
            "ALETHEIA_ENTITIES_YAML",
            "aletheia-entities.yaml"
        )
        
        self._admin_entities: dict[str, tuple[str, str]] = {}
        self._nlp = None
        self._spacy_available = False
        
        self._entity_document_frequency: dict[str, set[str]] = {}
        self._total_documents: int = 0
        self._processed_source_doc_ids: set[str] = set()
        self._pending_entities_by_doc: dict[str, set[str]] = {}
        
        self._load_admin_entities()
        self._load_spacy()
        
        self._initialized = True
    
    def _load_admin_entities(self) -> None:
        try:
            yaml_path = Path(self.yaml_path)
            if not yaml_path.exists():
                logger.warning(f"Entity YAML not found: {self.yaml_path}")
                return
            
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            
            if not data:
                logger.warning("Empty entity YAML")
                return
            
            for service in data.get("services", []):
                name = service.get("name", "")
                if not name:
                    continue
                
                norm = normalize_entity(name)
                self._admin_entities[norm] = (name, "admin_service")
                
                for alias in service.get("aliases", []):
                    norm_alias = normalize_entity(alias)
                    self._admin_entities[norm_alias] = (name, "admin_service")
            
            for project in data.get("projects", []):
                name = project.get("name", "")
                if not name:
                    continue
                
                norm = normalize_entity(name)
                self._admin_entities[norm] = (name, "admin_project")
                
                for alias in project.get("aliases", []):
                    norm_alias = normalize_entity(alias)
                    self._admin_entities[norm_alias] = (name, "admin_project")
            
            logger.info(f"Loaded {len(self._admin_entities)} admin entity variants")
            
        except Exception as e:
            logger.error(f"Failed to load admin entities: {e}")
    
    def _load_spacy(self) -> None:
        try:
            import spacy  # lazy: broken blis/DLL must not block admin-entity extraction
            self._nlp = spacy.load("en_core_web_sm")
            self._spacy_available = True
            logger.info("spaCy model loaded: en_core_web_sm")
        except OSError:
            logger.warning("spaCy model 'en_core_web_sm' not found. NER disabled.")
            self._spacy_available = False
        except Exception as e:
            logger.warning(f"spaCy load error: {e}. NER disabled.")
            self._spacy_available = False
    
    def extract(self, text: str, source_doc_id: str) -> list[EntityMention]:
        entities: dict[str, EntityMention] = {}
        
        normalized_text = text.lower()
        text_lower = text.lower()
        
        for norm_key, (canonical_name, entity_source) in self._admin_entities.items():
            if norm_key in normalized_text:
                if norm_key not in entities:
                    entities[norm_key] = EntityMention(
                        name=canonical_name,
                        normalized_name=norm_key,
                        entity_source=entity_source,
                    )
        
        if self._spacy_available and self._nlp:
            try:
                doc = self._nlp(text)
                for ent in doc.ents:
                    if not ent.text.strip():
                        continue
                    
                    ent_lower = ent.text.lower().strip()
                    if ent_lower in ENGINEERING_STOP_WORDS:
                        continue
                    
                    norm = normalize_entity(ent.text)
                    if not norm:
                        continue
                    
                    if norm in ENGINEERING_STOP_WORDS:
                        continue
                    
                    if norm not in entities:
                        entities[norm] = EntityMention(
                            name=ent.text.strip(),
                            normalized_name=norm,
                            entity_source="spacy",
                        )
            except Exception as e:
                logger.warning(f"spaCy NER error: {e}")
        
        entity_list = list(entities.values())
        scored_entities = []
        
        for entity in entity_list:
            idf_score = self.get_idf(entity.normalized_name)
            scored_entities.append((entity, idf_score))
        
        scored_entities.sort(key=lambda x: x[1], reverse=True)
        top_entities = [e for e, _ in scored_entities[:TOP_ENTITIES_PER_DOC]]
        
        return top_entities
    
    def update_idf(self, entities: list[EntityMention], source_doc_id: str) -> None:
        if source_doc_id not in self._pending_entities_by_doc:
            self._pending_entities_by_doc[source_doc_id] = set()
        
        for entity in entities:
            self._pending_entities_by_doc[source_doc_id].add(entity.normalized_name)
    
    def finalize_idf(self, source_doc_id: str) -> None:
        if source_doc_id in self._processed_source_doc_ids:
            return
        
        self._processed_source_doc_ids.add(source_doc_id)
        self._total_documents += 1
        
        entity_norms = self._pending_entities_by_doc.pop(source_doc_id, set())
        for norm in entity_norms:
            if norm not in self._entity_document_frequency:
                self._entity_document_frequency[norm] = set()
            self._entity_document_frequency[norm].add(source_doc_id)
    
    def get_idf(self, normalized_name: str) -> float:
        import math
        
        if normalized_name in self._admin_entities:
            return float(ADMIN_ENTITY_IDF_FLOOR)
        
        df = len(self._entity_document_frequency.get(normalized_name, set()))
        n = self._total_documents if self._total_documents > 0 else 1
        
        return math.log((n + 1) / (df + 1))
    
    def get_document_frequency(self, normalized_name: str) -> int:
        return len(self._entity_document_frequency.get(normalized_name, set()))
    
    @property
    def total_documents(self) -> int:
        return self._total_documents
    
    @property
    def admin_entities(self) -> dict[str, tuple[str, str]]:
        return self._admin_entities.copy()
    
    def clear_processed(self) -> None:
        self._processed_source_doc_ids.clear()


_entity_extractor_instance: EntityExtractor | None = None


def get_entity_extractor(yaml_path: str | None = None) -> EntityExtractor:
    global _entity_extractor_instance
    if _entity_extractor_instance is None:
        _entity_extractor_instance = EntityExtractor(yaml_path)
    return _entity_extractor_instance
