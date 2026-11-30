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
    max_results: int = 8
    llm_concurrency: int = 4                 # parallel LLM calls (free-tier safe)
    grounding_entailment_threshold: float = 0.4
    conflict_nli_threshold: float = 0.75
    relevance_threshold: float = 0.60
    cache_ttl_hours: int = 24

    # --- Models ---
    gemini_model: str = "gemini-2.0-flash-lite"
    gemini_embedding_model: str = "models/text-embedding-004"
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct"

    # --- ArXiv ---
    arxiv_request_delay_sec: float = 3.0     # ArXiv API policy: >= 3s between calls

    # --- Server ---
    data_dir: Optional[str] = None           # where DB, cache, vectors, logs live (Azure: /home/data)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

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
