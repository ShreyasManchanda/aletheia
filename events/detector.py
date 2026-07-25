import asyncio
import logging
import os
from datetime import datetime
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class EventDetector:
    def __init__(self, neo4j_client):
        self.neo4j = neo4j_client
    
    def detect_and_link(
        self,
        chunk: Any,
        tier_a_results: list,
        entity_extractor: Any,
    ) -> str | None:
        if not tier_a_results:
            return None
        
        created_event_id = None
        
        for ref in tier_a_results:
            ref_chunk_id = ref.ref_id
            ref_source = ref.ref_source
            
            existing_event = self.neo4j.get_event_by_document_id(ref_chunk_id)
            
            if existing_event:
                event_id = existing_event.get("event_id")
                self.neo4j.create_part_of_edge(chunk.chunk_id, event_id)
                logger.info(f"Linked {chunk.chunk_id[:8]} to existing event {event_id[:8]}")
                created_event_id = event_id
            else:
                event_entities = []
                for e in chunk.entities:
                    norm = e.normalized_name
                    if norm not in event_entities:
                        event_entities.append(norm)
                
                primary_entities = event_entities[:10]
                
                sources = [chunk.source, ref_source]
                
                created_at = chunk.created_at.isoformat()
                
                event_id = self.neo4j.create_event_node(
                    primary_entities=primary_entities,
                    sources=sources,
                    started_at=created_at,
                )
                
                if event_id:
                    self.neo4j.create_part_of_edge(chunk.chunk_id, event_id)
                    self.neo4j.create_part_of_edge(ref_chunk_id, event_id)
                    
                    self._generate_event_title_async(event_id, chunk)
                    
                    logger.info(f"Created event {event_id[:8]} from {chunk.source} + {ref_source}")
                    created_event_id = event_id
        
        return created_event_id
    
    def _generate_event_title_async(self, event_id: str, trigger_chunk: Any) -> None:
        try:
            import threading
            thread = threading.Thread(
                target=self._run_async_title_gen,
                args=(event_id, trigger_chunk),
                daemon=True,
            )
            thread.start()
        except Exception:
            logger.debug("Failed to spawn title gen thread, using fallback")
            self._set_fallback_title(event_id, trigger_chunk)
        else:
            self._set_fallback_title(event_id, trigger_chunk)
    
    def _run_async_title_gen(self, event_id: str, trigger_chunk: Any) -> None:
        try:
            import asyncio
            asyncio.run(self._generate_title_with_llm(event_id, trigger_chunk))
        except Exception as e:
            logger.warning(f"Async title generation failed: {e}")
            self._set_fallback_title(event_id, trigger_chunk)
    
    async def _generate_title_with_llm(self, event_id: str, trigger_chunk: Any) -> None:
        try:
            from shared.llm_client import llm_complete

            first_150 = trigger_chunk.text[:150] if len(trigger_chunk.text) > 150 else trigger_chunk.text

            prompt = f"""Generate a concise title (max 8 words) for an event based on this document excerpt:

Source: {trigger_chunk.source}
Text: {first_150}

Title:"""

            title_text = await asyncio.to_thread(
                llm_complete,
                prompt,
                model=os.environ.get("LLM_TITLE_MODEL") or os.environ.get("LLM_MODEL", "llama-3.1-8b-instant"),
                max_tokens=32,
                temperature=0.3,
            )

            if title_text:
                title = title_text.strip().strip('"').strip("'")[:100]
                self.neo4j.update_event_title(event_id, title)
                logger.info(f"Generated title for event {event_id[:8]}: {title}")
            else:
                self._set_fallback_title(event_id, trigger_chunk)

        except Exception as e:
            logger.warning(f"LLM title generation failed: {e}")
            self._set_fallback_title(event_id, trigger_chunk)
    
    def _set_fallback_title(self, event_id: str, trigger_chunk: Any) -> None:
        first_100 = trigger_chunk.text[:100] if trigger_chunk.text else "Untitled Event"
        first_100 = first_100.strip().replace("\n", " ")
        
        if len(first_100) > 80:
            first_100 = first_100[:80] + "..."
        
        title = f"Event: {first_100}"
        
        self.neo4j.update_event_title(event_id, title)
        logger.info(f"Set fallback title for event {event_id[:8]}")
