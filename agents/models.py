import re
import time

from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI

from config import OLLAMA_ORIGIN, settings

def _groq(model):
    if settings.APP_MODE == "live" and settings.GROQ_API_KEY:
        return ChatGroq(model=model, temperature=0, api_key=settings.GROQ_API_KEY,
                        timeout=30, max_retries=0)
    return None


def _google(model):
    if settings.APP_MODE == "live" and settings.GOOGLE_API_KEY:
        return ChatGoogleGenerativeAI(model=model, temperature=0, google_api_key=settings.GOOGLE_API_KEY,
                                      timeout=30, max_retries=0)
    return None


groq_large = _groq(settings.GROQ_LARGE_MODEL)
groq_fast = _groq(settings.GROQ_FAST_MODEL)
gemini_flash = _google(settings.GEMINI_FLASH_MODEL)
gemini_pro = _google(settings.GEMINI_PRO_MODEL)

from langchain_ollama import ChatOllama

def _local(**options):
    return ChatOllama(model=settings.LOCAL_CLASSIFY_MODEL, base_url=OLLAMA_ORIGIN,
                      temperature=0, keep_alive="5m" if settings.APP_MODE in ("team", "local") else 0,
                      client_kwargs={"timeout": 90, "trust_env": False}, **options)


local_classify = _local()
local_interview = _local(num_predict=160, num_ctx=4096) if settings.APP_MODE in ("team", "local") else None
profile_reader = (_local(format="json", num_predict=650, num_ctx=4096)
                  if settings.APP_MODE in ("team", "local") else groq_large)
activity_reader = profile_reader if settings.APP_MODE in ("team", "local") else groq_fast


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
    if llm is None:
        raise RuntimeError("Model provider is not configured.")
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
