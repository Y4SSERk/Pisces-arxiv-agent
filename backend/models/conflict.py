"""Conflict data model produced by the LLM-based contradiction detection pipeline.

A ``ConflictPair`` represents two papers whose claims contradict each other,
as scored by the LLM LLM with confidence above threshold.
"""

from pydantic import BaseModel


class ConflictPair(BaseModel):
    """A detected contradiction between two papers in different clusters.

    Produced by Stage 2 of the conflict detection pipeline (LLM LLM scoring).
    Only pairs with ``nli_score > CONFLICT_NLI_THRESHOLD`` (default 0.75)
    are surfaced.
    """

    paper_a_id: str
    paper_b_id: str
    paper_a_title: str
    paper_b_title: str
    claim_a: str           # Specific claim from paper A
    claim_b: str           # Specific claim from paper B that contradicts it
    nli_score: float       # NLI contradiction confidence (0.0–1.0)
    conflict_summary: str  # One-sentence description (LLM-generated)
