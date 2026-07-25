from abc import ABC, abstractmethod
from datetime import datetime
from typing import AsyncIterator

from shared.patterns import GITHUB_CLOSING_PATTERN, GITHUB_REF_PATTERN, JIRA_TICKET_PATTERN
from shared.types import CrossReference, NormalizedChunk, RawDocument


class BaseConnector(ABC):
    @abstractmethod
    async def bulk_pull(self, since: datetime | None = None) -> AsyncIterator[RawDocument]:
        pass
    
    @abstractmethod
    async def normalize(self, raw: RawDocument) -> NormalizedChunk:
        pass
    
    def extract_cross_references(self, text: str) -> list[CrossReference]:
        refs = []
        
        for match in JIRA_TICKET_PATTERN.finditer(text):
            refs.append(CrossReference(
                ref_type="jira_ticket",
                ref_id=match.group(1),
                source="explicit",
            ))
        
        for match in GITHUB_CLOSING_PATTERN.finditer(text):
            refs.append(CrossReference(
                ref_type="github_issue",
                ref_id=match.group(1),
                source="closing_keyword",
            ))
        
        for match in GITHUB_REF_PATTERN.finditer(text):
            refs.append(CrossReference(
                ref_type="github_issue",
                ref_id=match.group(1),
                source="text_reference",
            ))
        
        return refs
