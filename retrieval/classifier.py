import os
import re
import logging
from enum import Enum
from dataclasses import dataclass, field
from typing import Optional

from shared.normalize import normalize_entity

logger = logging.getLogger(__name__)


class QueryRoute(str, Enum):
    EVENT = "event"
    FACTUAL = "factual"
    GENERAL = "general"


_JIRA_PATTERN = re.compile(r"\b([A-Z][A-Z0-9]+-[1-9][0-9]*)\b")
_GITHUB_PR_PATTERN = re.compile(r"(?:PR|pull request)\s*#(\d+)", re.IGNORECASE)
_GITHUB_ISSUE_PATTERN = re.compile(r"issue\s*#(\d+)", re.IGNORECASE)
_GITHUB_CLOSING_PATTERN = re.compile(r"(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)", re.IGNORECASE)
_GITHUB_NUM_PATTERN = re.compile(r"#(\d+)")

_EVENT_PATTERNS = [
    r"what happened\s+\S+",
    r"timeline (?:of|for)",
    r"status of",
    r"what's (?:going on|happening) (?:with|in)",
    r"history (?:of|for)",
    r"progress (?:on|of)",
    r"update(?:s)? (?:on|about)",
    r"incident",
    r"outage",
    r"issue (?:with|on)",
]

# Reconstruction-shaped queries keep EVENT route even when a ticket ID is present.
# Bare "status of KAFKA-1234" stays FACTUAL via the ticket branch.
_RECONSTRUCTION_PATTERNS = [
    r"what happened\s+\S+",
    r"timeline (?:of|for)",
    r"what's (?:going on|happening) (?:with|in)",
    r"history (?:of|for)",
    r"progress (?:on|of)",
    r"update(?:s)? (?:on|about)",
    r"incident",
    r"outage",
    r"issue (?:with|on)",
]

QUERY_ENTITY_STOP_WORDS = {
    "what", "who", "when", "where", "why", "how", "which",
    "show", "tell", "give", "get", "find", "list",
    "the", "a", "an", "and", "or", "of", "in", "on", "to",
    "with", "from", "about", "for", "this", "that", "these",
    "those", "everything", "something", "anything", "me", "us",
    "happened", "happening", "status", "timeline", "history",
    "update", "updates", "progress", "last", "week", "errors",
    "error", "issue", "issues", "recently", "recent", "ago",
    "today", "yesterday", "tomorrow",
    # Too generic alone — keep only via multi-word / CamelCase forms
    "share", "session", "client", "broker", "server", "group",
    "log", "info", "fix", "bug", "code", "data",
}

_EVENT_OBJECT_RE = re.compile(
    r"(?:what\s+happened\s+(?:\S+)\s+|timeline\s+(?:of|for)\s+|"
    r"status\s+of\s+|history\s+(?:of|for)\s+|progress\s+(?:on|of)\s+|"
    r"updates?\s+(?:on|about)\s+|issue\s+(?:with|on)\s+|"
    r"what'?s\s+(?:going on|happening)\s+(?:with|in)\s+)(.+)$",
    re.IGNORECASE,
)
_CAMEL_RE = re.compile(r"\b[A-Z][a-z]+(?:[A-Z][a-zA-Z0-9]*)+\b")
_TITLE_CASE_RE = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\b")


@dataclass
class ClassifiedQuery:
    route: QueryRoute
    original_query: str
    entities: list[str] = field(default_factory=list)
    ticket_ids: list[str] = field(default_factory=list)
    github_refs: list[str] = field(default_factory=list)
    is_event_pattern: bool = False


def extract_jira_ids(text: str) -> list[str]:
    return _JIRA_PATTERN.findall(text)


def extract_github_refs(text: str) -> list[str]:
    refs = set()
    
    for match in _GITHUB_PR_PATTERN.finditer(text):
        refs.add(f"PR-{match.group(1)}")
    
    for match in _GITHUB_ISSUE_PATTERN.finditer(text):
        refs.add(f"ISSUE-{match.group(1)}")
    
    for match in _GITHUB_CLOSING_PATTERN.finditer(text):
        refs.add(f"ISSUE-{match.group(1)}")
    
    for match in _GITHUB_NUM_PATTERN.finditer(text):
        refs.add(f"#{match.group(1)}")
    
    return list(refs)


def detect_event_pattern(text: str) -> bool:
    text_lower = text.lower()
    for pattern in _EVENT_PATTERNS:
        if re.search(pattern, text_lower):
            return True
    return False


def is_reconstruction_query(text: str) -> bool:
    text_lower = text.lower()
    for pattern in _RECONSTRUCTION_PATTERNS:
        if re.search(pattern, text_lower):
            return True
    return False


def _accept_entity(raw: str) -> str | None:
    if not raw or not raw.strip():
        return None
    cleaned = raw.strip().strip("\"'`")
    # Reject LLM prose / sentence-like dumps
    if len(cleaned) > 48:
        return None
    if any(ch in cleaned for ch in ('"', "'", ":", ";", "?")):
        return None
    if len(cleaned.split()) > 4:
        return None

    normalized = normalize_entity(cleaned)
    if not normalized or len(normalized) <= 2 or len(normalized) > 40:
        return None
    if normalized in QUERY_ENTITY_STOP_WORDS:
        return None
    # Common classifier hallucinations
    if any(
        bad in normalized
        for bad in ("thereare", "noclear", "inthequery", "entities", "mentioned")
    ):
        return None
    return normalized


def extract_query_entities(text: str) -> list[str]:
    if not text or not text.strip():
        return []

    candidates: list[str] = []

    for match in _TITLE_CASE_RE.findall(text):
        candidates.append(match)

    for match in _CAMEL_RE.findall(text):
        candidates.append(match)

    object_match = _EVENT_OBJECT_RE.search(text.strip())
    if object_match:
        phrase = object_match.group(1).strip()
        # Drop trailing punctuation and leading articles
        phrase = re.sub(r"[?!.]+$", "", phrase).strip()
        phrase = re.sub(r"^(?:the|a|an)\s+", "", phrase, flags=re.IGNORECASE).strip()
        # Pronoun-only objects ("it", "this") are not entities
        if phrase and phrase.lower() not in {
            "it", "this", "that", "them", "these", "those", "something", "anything"
        }:
            candidates.append(phrase)
            words = re.findall(r"[a-zA-Z][a-zA-Z0-9]*", phrase)
            for word in words:
                candidates.append(word)
            for i in range(len(words) - 1):
                candidates.append(f"{words[i]} {words[i + 1]}")

    entities: list[str] = []
    for candidate in candidates:
        accepted = _accept_entity(candidate)
        if accepted:
            entities.append(accepted)

    jira_refs = _JIRA_PATTERN.findall(text)
    for ref in jira_refs:
        project_part = re.match(r"([A-Z]+)", ref)
        if project_part:
            accepted = _accept_entity(project_part.group(1))
            if accepted:
                entities.append(accepted)

    return list(set(entities))


def classify_with_llm(query: str) -> Optional[ClassifiedQuery]:
    try:
        from shared.llm_client import llm_complete
    except Exception:
        return None

    model_name = os.environ.get("LLM_CLASSIFIER_MODEL") or os.environ.get("LLM_MODEL", "llama-3.1-8b-instant")

    try:
        classification_text = llm_complete(
            f"""Classify this query as one of: event, factual, general.

Query: "{query}"

- "event": asking about what happened, timeline, history, incidents, outages, progress updates
- "factual": asking for specific information about a ticket, PR, issue, or document
- "general": broad research question, conceptual explanation, or anything else

Reply with exactly one word: event, factual, or general""",
            model=model_name,
            max_tokens=10,
            temperature=0.0,
        )

        if classification_text:
            classification = classification_text.strip().lower()
            if classification in ("event", "factual", "general"):
                route = QueryRoute(classification)

                entity_text = llm_complete(
                    f"""Extract key entities (project names, system names, proper nouns) from this query.
Return them as a comma-separated list, or "none" if no clear entities.

Query: "{query}"

Entities:""",
                    model=model_name,
                    max_tokens=128,
                    temperature=0.0,
                )
                entities = []
                if entity_text:
                    entity_text = entity_text.strip()
                    if entity_text.lower() != "none":
                        for ent in entity_text.split(","):
                            accepted = _accept_entity(ent.strip())
                            if accepted:
                                entities.append(accepted)

                return ClassifiedQuery(
                    route=route,
                    original_query=query,
                    entities=list(set(entities)),
                )

    except Exception as e:
        logger.warning(f"LLM classification failed: {e}")

    return None


def classify(query: str) -> ClassifiedQuery:
    if not query or not query.strip():
        return ClassifiedQuery(
            route=QueryRoute.GENERAL,
            original_query=query or "",
        )
    
    jira_ids = extract_jira_ids(query)
    github_refs = extract_github_refs(query)
    is_event = detect_event_pattern(query)
    
    entities = extract_query_entities(query)
    
    if jira_ids:
        for jid in jira_ids:
            accepted = _accept_entity(jid.split("-")[0])
            if accepted:
                entities.append(accepted)
        entities = list(set(entities))

    # Reconstruction queries stay on EVENT even when a ticket ID is present.
    if is_reconstruction_query(query):
        return ClassifiedQuery(
            route=QueryRoute.EVENT,
            original_query=query,
            entities=entities,
            ticket_ids=jira_ids,
            github_refs=github_refs,
            is_event_pattern=True,
        )

    if jira_ids or github_refs:
        return ClassifiedQuery(
            route=QueryRoute.FACTUAL,
            original_query=query,
            entities=entities,
            ticket_ids=jira_ids,
            github_refs=github_refs,
            is_event_pattern=False,
        )

    if is_event:
        return ClassifiedQuery(
            route=QueryRoute.EVENT,
            original_query=query,
            entities=entities,
            ticket_ids=jira_ids,
            github_refs=github_refs,
            is_event_pattern=True,
        )
    
    gemini_result = classify_with_llm(query)
    
    if gemini_result:
        gemini_result.ticket_ids = jira_ids
        gemini_result.github_refs = github_refs
        if entities and not gemini_result.entities:
            gemini_result.entities = entities
        return gemini_result
    
    return ClassifiedQuery(
        route=QueryRoute.GENERAL,
        original_query=query,
        entities=entities,
        ticket_ids=jira_ids,
        github_refs=github_refs,
        is_event_pattern=False,
    )
