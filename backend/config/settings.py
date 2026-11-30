"""Centralised application settings via Pydantic Settings.

This is the ONLY module that reads environment variables. All other modules
import ``get_settings()`` to access validated configuration values.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


from typing import Optional

class Settings(BaseSettings):
    """Validated application settings loaded from ``.env`` or environment."""

    # --- API Keys ---
    gemini_api_key: Optional[str] = None
    gemini_backup_api_key: Optional[str] = None
    openrouter_api_key: Optional[str] = None
    qdrant_url: str = "local"
    qdrant_api_key: Optional[str] = None
    qdrant_collection_name: str = "pisces_papers"

    # --- Pipeline Config ---
    max_results: int = 25
    conflict_nli_threshold: float = 0.75
    relevance_threshold: float = 0.60
    cache_ttl_hours: int = 24

    # --- Evaluation ---
    eval_enabled: bool = True
    
    # --- Circuit Breakers & Kill Switches ---
    use_gemini: bool = False

    class Config:
        env_file = ["../.env", ".env"]
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the validated Settings singleton.

    Uses ``lru_cache`` so the ``.env`` file is parsed exactly once per process.
    Never call ``os.environ`` directly — always use this function.

    Returns:
        Validated Settings instance.
    """
    return Settings()
