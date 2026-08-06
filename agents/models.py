import re
import time

from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI

from config import settings

groq_large = ChatGroq(model=settings.GROQ_LARGE_MODEL, temperature=0, api_key=settings.GROQ_API_KEY)
groq_fast = ChatGroq(model=settings.GROQ_FAST_MODEL, temperature=0, api_key=settings.GROQ_API_KEY)

gemini_flash = ChatGoogleGenerativeAI(model=settings.GEMINI_FLASH_MODEL, temperature=0, google_api_key=settings.GOOGLE_API_KEY)
gemini_pro = ChatGoogleGenerativeAI(model=settings.GEMINI_PRO_MODEL, temperature=0, google_api_key=settings.GOOGLE_API_KEY)

OLLAMA_AVAILABLE = True

try:
    from langchain_ollama import ChatOllama

    local_classify = ChatOllama(model=settings.LOCAL_CLASSIFY_MODEL, temperature=0, keep_alive=0)
    local_validate = ChatOllama(model=settings.LOCAL_VALIDATE_MODEL, temperature=0, keep_alive=0)
except Exception:
    OLLAMA_AVAILABLE = False
    local_classify = groq_fast
    local_validate = groq_fast


_RETRY_DELAY = re.compile(r"retryDelay['\"]?\s*:\s*['\"]?(\d+(?:\.\d+)?)")
_RATE_LIMIT_MARKERS = ("429", "RESOURCE_EXHAUSTED", "rate limit", "quota")


def _is_rate_limit(exc: Exception) -> bool:
    text = str(exc)
    return any(marker.lower() in text.lower() for marker in _RATE_LIMIT_MARKERS)


def _retry_after(exc: Exception, attempt: int) -> float:
    """Honour the server's own retryDelay when it gives one, otherwise back off
    exponentially. Gemini's free tier allows only 5 requests per minute, so the
    suggested delay is typically 10-15 seconds."""
    match = _RETRY_DELAY.search(str(exc))
    if match:
        return min(float(match.group(1)) + 1.0, 60.0)
    return min(5.0 * (2 ** attempt), 60.0)


def invoke_with_retry(llm, prompt, max_attempts: int = 3):
    """Invokes a chat model, retrying on provider rate limits.

    Gemini's free tier limit is per minute, not per day, so a user answering
    discovery questions quickly will trip it during a single normal session.
    Anything that is not a rate limit is raised immediately -- retrying a bad
    request or a missing model just wastes the user's time.
    """
    for attempt in range(max_attempts):
        try:
            return llm.invoke(prompt)
        except Exception as e:
            # The final attempt re-raises, so this loop never falls through.
            if not _is_rate_limit(e) or attempt == max_attempts - 1:
                raise
            time.sleep(_retry_after(e, attempt))


def response_text(response) -> str:
    """Normalises a chat response to plain text. Newer Gemini builds return a
    list of content parts rather than a string."""
    content = getattr(response, "content", "") or ""
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and "text" in part:
                parts.append(str(part["text"]))
        return " ".join(parts).strip()
    return str(content).strip()
