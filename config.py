from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # -- Environment -----------------------------------------------------
    ENV: str = "development"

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
    LOCAL_CLASSIFY_MODEL: str = "llama3.2:3b"
    LOCAL_VALIDATE_MODEL: str = "qwen2.5:7b"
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

    # -- Business / presumptive taxation ----------------------------------------
    PRESUMPTIVE_44AD_RATE_DIGITAL: float = 0.06
    PRESUMPTIVE_44AD_RATE_CASH: float = 0.08
    PRESUMPTIVE_44ADA_RATE: float = 0.50

    # ============================================================================
    # Tax constants -- FY 2026-27 / AY 2026-27
    # ============================================================================

    # Standard deduction u/s 16(ia), salary income only.
    # Finance (No. 2) Act 2024 raised this to 75,000 for the NEW regime only and
    # Finance Act 2025 left both figures alone;
    # the old regime stays at 50,000. They are not the same value -- using
    # 75,000 for both under-taxes every old-regime computation.
    STANDARD_DEDUCTION_OLD: int = 50_000
    STANDARD_DEDUCTION_NEW: int = 75_000

    # Section 80C
    MAX_80C: int = 1_50_000

    # Section 80CCD(1B) -- additional NPS, over and above 80C
    MAX_80CCD_1B: int = 50_000

    # Section 80D -- health insurance premium (self/family and parents,
    # each with a separate senior-citizen limit)
    MAX_80D_SELF_FAMILY: int = 25_000
    MAX_80D_SELF_FAMILY_SENIOR: int = 50_000
    MAX_80D_PARENTS: int = 25_000
    MAX_80D_PARENTS_SENIOR: int = 50_000

    # Section 24(b) -- home loan interest, self-occupied property
    MAX_SECTION_24: int = 2_00_000

    # Section 87A rebate
    REBATE_87A_OLD_INCOME_LIMIT: int = 5_00_000
    REBATE_87A_OLD_MAX: int = 12_500
    REBATE_87A_NEW_INCOME_LIMIT: int = 12_00_000
    REBATE_87A_NEW_MAX: int = 60_000

    # Cess
    CESS_RATE: float = 0.04

    # Old regime slab boundaries FY 2026-27 -- unchanged by Finance Act 2025
    OLD_SLAB_1_LIMIT: int = 2_50_000    # 0 - 2.5L: nil
    OLD_SLAB_2_LIMIT: int = 5_00_000    # 2.5 - 5L: 5%
    OLD_SLAB_3_LIMIT: int = 10_00_000   # 5 - 10L: 20%
    # 10L+: 30%

    # New regime slab boundaries FY 2026-27 (Section 115BAC), rebuilt by
    # Finance Act 2025: seven bands, and a 25% band that did not exist before.
    NEW_SLAB_1_LIMIT: int = 4_00_000    # 0 - 4L: nil
    NEW_SLAB_2_LIMIT: int = 8_00_000    # 4 - 8L: 5%
    NEW_SLAB_3_LIMIT: int = 12_00_000   # 8 - 12L: 10%
    NEW_SLAB_4_LIMIT: int = 16_00_000   # 12 - 16L: 15%
    NEW_SLAB_5_LIMIT: int = 20_00_000   # 16 - 20L: 20%
    NEW_SLAB_6_LIMIT: int = 24_00_000   # 20 - 24L: 25%
    # 24L+: 30%


settings = Settings()
