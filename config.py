import os
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # -- Environment -----------------------------------------------------
    ENV: str = "development"
    APP_MODE: Literal["live", "demo", "team", "local"] = "live"

    # -- API keys ----------------------------------------------------------
    GROQ_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""

    # -- Model names ---------------------------------------------------------
    # Groq retired the entire Llama family; llama-3.3-70b-versatile and
    # llama-3.1-8b-instant now return 404 model_not_found. These are the
    # current large/fast pair on the platform, both verified working.
    GROQ_LARGE_MODEL: str = "openai/gpt-oss-120b"
    GROQ_FAST_MODEL: str = "openai/gpt-oss-20b"
    # Gemini 1.5 Flash/Pro (named in the architecture doc) were retired by
    # Google and now 404. Their 2.5 replacements are closed to new API projects
    # -- Google returns "no longer available to new users" -- so a freshly
    # created key can only reach the Gemini 3 family.
    #
    # Free-tier quotas on a new project are far tighter than the architecture
    # assumed (it expected 1500/day). Measured on this key:
    #   gemini-3-flash-preview   20 requests PER DAY
    #   gemini-2.0-flash / -lite unavailable (limit 0)
    #   gemini-3.1-flash-lite    still serving
    # A single filing session uses 5-10 discovery calls plus the XAI write-up,
    # so the lite model is the only one that survives normal use. Both the
    # discovery loop and n14 fall back to Groq when Gemini is exhausted.
    GEMINI_FLASH_MODEL: str = "gemini-3.1-flash-lite"
    GEMINI_PRO_MODEL: str = "gemini-3-pro-preview"
    TEAM_OLLAMA_PORT: int = 11439
    LOCAL_CLASSIFY_MODEL: str = "llama3.2:3b"
    # Q4_K_M (3.4GB) rather than the default `latest` tag, which is the bf16
    # build at 9.3GB -- too large for a laptop and inconsistent with the
    # Q4_K_M quantization used by the other two local models.
    NUEXTRACT_MODEL: str = "numind/nuextract3:Q4_K_M"

    # -- Paths ---------------------------------------------------------------
    UPLOAD_DIR: Path = Path("data/uploads")
    OUTPUT_DIR: Path = Path("data/outputs")
    SESSIONS_DB: Path = Path("data/sessions.db")   # production checkpointer

    # -- Confidence thresholds ------------------------------------------------
    CONFIDENCE_THRESHOLD_WARN: float = 0.70
    CONFIDENCE_THRESHOLD_ERROR: float = 0.50

    # -- OCR -------------------------------------------------------------------
    MIN_NATIVE_TEXT_LENGTH: int = 200
    OCR_DPI: int = 300


# The isolated team worker never reads development .env credentials.
settings = Settings(_env_file=None) if os.getenv("APP_MODE") in ("team", "local") else Settings()
OLLAMA_ORIGIN = (f"http://127.0.0.1:{settings.TEAM_OLLAMA_PORT}"
                 if settings.APP_MODE == "team" else "http://localhost:11434")
