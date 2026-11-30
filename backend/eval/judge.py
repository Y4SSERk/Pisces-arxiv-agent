"""LLM-as-judge evaluation harness.

Evaluates the quality of a generated literature review on five rubric
dimensions using the configured LLM provider. Scores are written to the SQLite
``runs`` table.
"""

import json
import logging
from typing import Any, Optional

from agent.state import PipelineState
from services.llm_service import llm_complete
import uuid
from services.db_service import update_run_status
from database import async_session_maker
from utils.token_utils import count_tokens, truncate_to_token_budget
from utils.path_utils import read_prompt

logger = logging.getLogger(__name__)


async def evaluate_review(
    state: PipelineState,
    review_text: str,
) -> Optional[dict[str, Any]]:
    """Run the LLM-as-judge evaluation on a completed review.

    Constructs the evaluation prompt with the original query, paper
    abstracts, and generated review, then sends it to LLM for scoring.
    Results are written to the SQLite ``runs`` table.

    Args:
        state: Pipeline state with ``clean_papers``, ``query``, and ``run_id``.
        review_text: The completed literature review markdown.

    Returns:
        Parsed evaluation scores dict, or ``None`` on failure.
    """
    query = state["query"]
    run_id = state["run_id"]
    papers = state.get("clean_papers", [])

    logger.info("Running LLM-as-judge evaluation for run %s", run_id)

    # Build abstracts context.
    # Always truncate to 100 tokens per abstract upfront — this is the default
    # budget, not a fallback. If the full prompt is still too large after this
    # (e.g. very many papers), we scale down further in a single pass rather
    # than making a wasted LLM call at full size first.
    abstract_token_limit = 100
    template = read_prompt("eval_judge.txt")

    def _build_prompt(per_abstract_tokens: int) -> str:
        parts = []
        for p in papers:
            truncated = truncate_to_token_budget(p.abstract, max_tokens=per_abstract_tokens)
            parts.append(
                f"[{p.paper_id}] {p.title}\n"
                f"Authors: {', '.join(p.authors)}\n"
                f"Abstract: {truncated}\n"
            )
        abstracts_text = "\n---\n".join(parts)
        return (
            template
            .replace("{query}", query)
            .replace("{abstracts}", abstracts_text)
            .replace("{review}", review_text)
        )

    prompt = _build_prompt(abstract_token_limit)
    prompt_tokens = count_tokens(prompt)

    # If still over budget after 100-token truncation, scale down proportionally
    # in one shot — avoid a second LLM call just to shrink the prompt.
    if prompt_tokens > 1_400 and papers:
        # Estimate how many tokens per abstract we can afford
        overhead = prompt_tokens - abstract_token_limit * len(papers)
        headroom = max(1_400 - overhead, 0)
        scaled_limit = max(25, headroom // len(papers))
        logger.warning(
            "Eval prompt too large (%d tokens) — scaling abstracts to %d tokens each.",
            prompt_tokens, scaled_limit,
        )
        prompt = _build_prompt(scaled_limit)

    try:
        raw = await llm_complete(
            prompt,
            system_prompt="You are an expert scientific peer reviewer evaluating an AI-generated literature review. Output ONLY valid JSON matching the exact schema requested.",
            node="eval_judge",
            temperature=0.1,
            max_tokens=1024
        )

        # Strip markdown fences if the model wraps the JSON
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[-1]
        if raw.endswith("```"):
            raw = raw.rsplit("```", 1)[0]
        raw = raw.strip()

        scores = json.loads(raw)
        logger.info("Evaluation scores: %s", scores)

        # --- Normalise conflict_quality score ---
        # The model may return the string "N/A", JSON null, or a valid int/float.
        # Any non-numeric value must become Python None so PostgREST writes SQL
        # NULL to the FLOAT column instead of crashing with error 22P02.
        raw_conflict_score = scores.get("conflict_quality", {}).get("score")
        if isinstance(raw_conflict_score, (int, float)):
            conflict_score: Optional[float] = float(raw_conflict_score)
        else:
            # Covers: "N/A", None, missing key, or any other non-numeric value
            conflict_score = None
            if raw_conflict_score is not None:
                logger.debug(
                    "conflict_quality score normalised to None (was %r)",
                    raw_conflict_score,
                )

        # --- Normalise all scores to int ---
        # All eval columns in SQLite are INTEGER. The LLM may return
        # floats (e.g. 5.0) or strings — coerce everything safely.
        def _to_int(val) -> Optional[int]:
            if val is None:
                return None
            if isinstance(val, (int, float)):
                return int(val)
            # Non-numeric (e.g. "N/A") → None
            return None

        # Build SQLite payload — None values are excluded so the column
        # is left untouched (no write) rather than written as NULL.
        # conflict_quality is the only dimension that legitimately has no score.
        eval_update = {
            "eval_coverage": _to_int(scores.get("coverage", {}).get("score")),
            "eval_accuracy": _to_int(scores.get("accuracy", {}).get("score")),
            "eval_coherence": _to_int(scores.get("coherence", {}).get("score")),
            "eval_conflict_qual": _to_int(conflict_score),
            "eval_citation_qual": _to_int(scores.get("citation_quality", {}).get("score")),
            "eval_overall": _to_int(scores.get("overall")),
        }
        # Exclude None values — PostgREST PATCH only updates provided keys.
        # This means conflict_qual is simply not written when N/A (correct)
        # rather than crashing with a type error.
        eval_update = {k: v for k, v in eval_update.items() if v is not None}

        if eval_update:
            async with async_session_maker() as session:
                await update_run_status(session, uuid.UUID(run_id), "complete", **eval_update)
            logger.info("Eval scores written to Postgres for run %s", run_id)

        return scores

    except json.JSONDecodeError as exc:
        logger.error("Failed to parse eval JSON: %s", exc)
        return None
    except Exception as exc:
        logger.error("Evaluation failed: %s", exc)
        return None
