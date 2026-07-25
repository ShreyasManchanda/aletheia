import logging
import os

from openai import OpenAI

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "llama-3.1-8b-instant"
_PLACEHOLDERS = {"your-gemini-api-key", "your-company-llm-api-key"}


def _valid(key: str | None) -> str | None:
    return key if (key and key not in _PLACEHOLDERS) else None


def get_llm_client(
    model: str | None = None,
    max_retries: int = 0,
    timeout: float = 15.0,
) -> tuple[OpenAI, str]:
    """
    Returns (OpenAI client, resolved_model_name).

    Key resolution order (first valid key wins):
      1. OPENAI_API_KEY (+ OPENAI_BASE_URL)      -> Groq / OpenAI-compatible
      2. GEMINI_API_KEY                          -> Gemini OpenAI-compatible endpoint
      3. COMPANY_LLM_API_KEY (+ COMPANY_BASE_URL) -> Custom company provider

    Raises ValueError if no valid key is configured. max_retries defaults to 0
    so a dead key fails fast instead of retrying for 30+ seconds.
    """
    openai_key = _valid(os.environ.get("OPENAI_API_KEY"))
    gemini_key = _valid(os.environ.get("GEMINI_API_KEY"))
    company_key = _valid(os.environ.get("COMPANY_LLM_API_KEY"))

    if openai_key:
        api_key = openai_key
    elif gemini_key:
        api_key = gemini_key
    elif company_key:
        api_key = company_key
    else:
        raise ValueError("No valid LLM API key configured")

    resolved_model = model or os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    base_url = os.environ.get("OPENAI_BASE_URL")

    if not base_url and api_key == gemini_key:
        base_url = "https://generativelanguage.googleapis.com/v1beta/openai/"

    if not base_url and api_key == company_key:
        base_url = os.environ.get("COMPANY_BASE_URL", "")

    client = OpenAI(
        api_key=api_key,
        base_url=base_url if base_url else None,
        max_retries=max_retries,
        timeout=timeout,
    )

    return client, resolved_model


def llm_complete(
    prompt: str,
    model: str | None = None,
    max_tokens: int = 512,
    temperature: float = 0.3,
    json_mode: bool = False,
    max_retries: int = 0,
    timeout: float = 15.0,
) -> str | None:
    """
    Convenience wrapper: single-turn user prompt -> text, or None on failure.
    """
    try:
        client, resolved_model = get_llm_client(model=model, max_retries=max_retries, timeout=timeout)
        messages = [{"role": "user", "content": prompt}]
        kwargs: dict = {
            "model": resolved_model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        resp = client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content
    except Exception as e:
        logger.warning(f"LLM call failed: {e}")
        return None
