import logging
import os
from pathlib import Path

from openai import OpenAI

logger = logging.getLogger(__name__)

SYSTEM_PROMPT_PATH = Path(__file__).parent / "prompts" / "system.md"

DEFAULT_MAX_TOKENS = 1024
DEMO_MAX_TOKENS = 512

_SYSTEM_PROMPT_CACHE: str | None = None


def load_system_prompt() -> str:
    global _SYSTEM_PROMPT_CACHE
    if _SYSTEM_PROMPT_CACHE is not None:
        return _SYSTEM_PROMPT_CACHE
    if not SYSTEM_PROMPT_PATH.exists():
        _SYSTEM_PROMPT_CACHE = "You are Aletheia, a helpful research assistant."
    else:
        _SYSTEM_PROMPT_CACHE = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
    return _SYSTEM_PROMPT_CACHE


def format_chunks_for_prompt(chunks: list[dict]) -> str:
    if not chunks:
        return "No relevant documents found."
    
    from retrieval.context_assembler import get_chunk_score
    
    parts = []
    for i, chunk in enumerate(chunks, 1):
        source = chunk.get("source", "unknown")
        source_scope_name = chunk.get("source_scope_name", chunk.get("source_scope", "unknown"))
        text = chunk.get("text", "")
        score = get_chunk_score(chunk)
        
        parts.append(f"[{i}] Source: {source} / {source_scope_name} (relevance: {score:.2f})\n{text}\n")
    
    return "\n".join(parts)


def generate_answer(
    query: str,
    chunks: list[dict],
    conversation_history: list[dict] | None = None,
    demo_mode: bool = False,
) -> str:
    system_prompt = load_system_prompt()
    
    chunks_context = format_chunks_for_prompt(chunks)
    
    user_message = f"""Context from company knowledge:

{chunks_context}

---

User question: {query}"""
    
    messages = [{"role": "system", "content": system_prompt}]
    
    if conversation_history:
        history_limit = 4 if demo_mode else 8
        for turn in conversation_history[-history_limit:]:
            role = turn.get("role", "user")
            content = turn.get("content", "")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})
    
    messages.append({"role": "user", "content": user_message})
    
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY") or os.environ.get("GEMINI_API_KEY") or os.environ.get("COMPANY_LLM_API_KEY")
    base_url = os.environ.get("OPENAI_BASE_URL") or os.environ.get("LLM_BASE_URL") or os.environ.get("GEMINI_BASE_URL")
    model = os.environ.get("LLM_MODEL") or os.environ.get("GEMINI_MODEL") or "gpt-4o-mini"

    # If using Gemini key and no explicit base URL, default to Gemini OpenAI-compatible endpoint
    real_company_key = os.environ.get("COMPANY_LLM_API_KEY")
    if real_company_key == "your-company-llm-api-key":
        real_company_key = None
    is_gemini = api_key and not os.environ.get("OPENAI_API_KEY") and not os.environ.get("LLM_API_KEY") and not real_company_key
    if is_gemini and not base_url:
        base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"
    if is_gemini and not os.environ.get("LLM_MODEL") and not os.environ.get("GEMINI_MODEL"):
        model = "gemini-2.5-flash-lite"
    
    max_tokens = DEMO_MAX_TOKENS if demo_mode else DEFAULT_MAX_TOKENS
    
    if not api_key or api_key == "your-company-llm-api-key":
        if chunks:
            return chunks[0].get("text", "No answer available.")
        return "No answer available."
    
    client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
    
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=0.3,
        )
        return response.choices[0].message.content or "No answer generated."
    except Exception as e:
        logger.error(f"LLM generation failed: {e}")
        if chunks:
            return chunks[0].get("text", "No answer available.")[:500]
        return "Unable to generate an answer at this time."
