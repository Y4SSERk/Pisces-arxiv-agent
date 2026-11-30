"""Token budget management for LLM API calls (12,000 token max per request)."""

from __future__ import annotations
import logging
import tiktoken

logger = logging.getLogger(__name__)

_ENCODER = tiktoken.get_encoding("cl100k_base")

GROQ_MAX_PROMPT_TOKENS = 12_000  # Maximum prompt tokens for LLM API per request

MODEL_TPM_LIMITS: dict[str, int] = {
    "llama-3.3-70b-specdec":   6_000,
    "llama-3.1-8b-instant":    6_000,
}
# Literature reviews rarely need 4k tokens of output. 2k is plenty and
# leaves more room for abstracts in the prompt.
FALLBACK_COMPLETION_TOKENS = 2_048


def get_max_prompt_tokens(model: str) -> int:
    """Return the safe prompt token budget for a given LLM model."""
    limit = MODEL_TPM_LIMITS.get(model, 6_000)
    # Never use more than 90% of TPM limit to avoid 429s
    return int(limit * 0.9) - FALLBACK_COMPLETION_TOKENS


def count_tokens(text: str) -> int:
    return len(_ENCODER.encode(text))


def select_papers_within_budget(
    papers: list[dict[str, str]],
    prompt_overhead_tokens: int,
    model: str = "llama-3.3-70b-specdec",
) -> list[dict[str, str]]:
    available = get_max_prompt_tokens(model) - prompt_overhead_tokens
    selected, used = [], 0

    # Minimum 150 tokens per abstract to ensure some content
    min_per_paper = 150

    for paper in papers:
        paper_text = f"{paper['title']} {paper['abstract']}"
        tokens = count_tokens(paper_text)

        if used + min_per_paper > available:
            logger.warning("Token budget exhausted — skipping remaining papers.")
            break

        if used + tokens > available:
            # Skip this paper if it would exceed the budget (do not truncate)
            logger.info(f"Skipping paper {paper.get('paper_id', '')} due to token budget.")
            continue

        selected.append(paper)
        used += tokens
    return selected


def truncate_to_token_budget(text: str, max_tokens: int) -> str:
    """Truncate a string to fit within a given token budget."""
    tokens = _ENCODER.encode(text)
    if len(tokens) <= max_tokens:
        return text
    return _ENCODER.decode(tokens[:max_tokens])
