"""LangGraph agent — orchestration layer for the Pisces pipeline."""

from pathlib import Path
from uuid import uuid4

from config.settings import get_settings

_PROMPT_PATH = Path(__file__).resolve().parents[1] / "system_prompt.txt"
_RAW_PROMPT = _PROMPT_PATH.read_text(encoding="utf-8")


def get_system_prompt(run_id: str | None = None, model: str | None = None) -> str:
    """Return the system prompt with run_id and model filled in.

    Args:
        run_id: Pipeline run identifier. Defaults to a new UUID.
        model: Model name. Defaults to the primary model from settings.

    Returns:
        Formatted system prompt string.
    """
    settings = get_settings()
    return _RAW_PROMPT.format(
        run_id=run_id or str(uuid4()),
        model=model or "llama-3.3-70b-specdec",
    )


SYSTEM_PROMPT = _RAW_PROMPT  # Raw template, for tests and static access
