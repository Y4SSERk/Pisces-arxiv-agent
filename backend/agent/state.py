"""Pipeline state schema — single source of truth for the LangGraph pipeline.

``PipelineState`` is a ``TypedDict`` that flows through all five pipeline nodes.
Each node reads the fields it needs and writes its outputs back into state.

**Important:** ``stream_queue`` is an ``asyncio.Queue`` and is NOT
JSON-serialisable. LangGraph checkpointing is disabled for MVP.
"""

import asyncio
from typing import Optional, TypedDict

import numpy as np

from models.conflict import ConflictPair
from models.paper import CleanPaper, RawPaper, EvidenceRecord


class PipelineState(TypedDict):
    """Typed state flowing through the 5-node LangGraph pipeline."""

    # --- Input ---
    query: str
    max_results: int

    # --- Node 1 output ---
    raw_papers: list[RawPaper]
    arxiv_query: Optional[str]  # Gemini-reformulated ArXiv API expression

    # --- Node 2 output ---
    clean_papers: list[CleanPaper]

    # --- Node 3 output ---
    embeddings: Optional[np.ndarray]  # None if embedding failed → triggers fallback
    paper_ids: list[str]

    # --- Node 4 output ---
    evidence_records: dict[str, EvidenceRecord]
    clusters: dict[int, list[CleanPaper]]
    theme_analytics: dict[int, dict]
    conflicts: list[ConflictPair]

    # --- Node 5 output ---
    gap_candidates: list[dict]
    stream_queue: Optional[asyncio.Queue]  # asyncio.Queue[str | None]
    review_complete: bool
    unverified_synthesis: Optional[str]
    gap_result: Optional[dict]

    # --- Node 6 output ---
    final_synthesis: Optional[str]
    grounding_checks: Optional[dict]
    evaluation_scores: Optional[dict]

    # --- Metadata ---
    run_id: str
    cache_hit: bool
    errors: list[str]

