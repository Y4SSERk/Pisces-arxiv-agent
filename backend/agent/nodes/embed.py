"""Node 3: Embed and Store — embed papers and persist to local Qdrant.

Embeds ``title + " " + abstract`` via Gemini embeddings,
then upserts the vectors to the local Qdrant collection.
"""

import asyncio
import logging

import numpy as np
from tenacity import retry, stop_after_attempt, wait_exponential

from agent.state import PipelineState
from config.settings import get_settings
from services.embedding_service import embed_texts, EmbeddingError
from services.qdrant_service import ensure_collection, upsert_papers
import uuid
from database import async_session_maker
from services.db_service import update_run_status
from utils.hash_utils import hash_query

logger = logging.getLogger(__name__)


# 1. Resilient Embedding: Retry up to 3 times with exponential backoff
@retry(
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(3),
    reraise=True
)
async def _embed_with_retry(texts: list[str]) -> np.ndarray:
    """Wrapper to retry embedding batches upon failure."""
    return await embed_texts(texts)


async def embed_and_store(state: PipelineState) -> PipelineState:
    """Embed cleaned papers and store in Qdrant + SQLite concurrently.

    On embedding failure, sets ``state["embeddings"] = None`` to trigger
    the fallback conditional edge (skip clustering, go straight to synthesis).

    Args:
        state: Pipeline state with ``clean_papers`` from Node 2.

    Returns:
        Updated state with ``embeddings`` and ``paper_ids`` populated.
    """
    papers = state.get("clean_papers", [])
    query = state["query"]
    run_id = state["run_id"]
    query_hash = hash_query(query)

    logger.info("Node 3 — Embedding %d papers", len(papers))

    if not papers:
        state["embeddings"] = None
        state["paper_ids"] = []
        state["errors"].append("No papers to embed after cleaning.")
        return state

    # 3. Async Handling: use async_session_maker for synchronous DB operations to avoid blocking
    try:
        async with async_session_maker() as session:
            await update_run_status(session, uuid.UUID(run_id), "running", paper_count=len(papers))
    except Exception as exc:
        logger.warning("Failed to update run in Postgres: %s", exc)

    # Embed texts
    texts = [f"{p.title} {p.abstract}" for p in papers]
    paper_ids = [p.paper_id for p in papers]

    try:
        embeddings = await _embed_with_retry(texts)
        state["embeddings"] = embeddings
        state["paper_ids"] = paper_ids
        if embeddings is not None:
            logger.info("Embedded %d papers → shape %s", len(papers), embeddings.shape)
        else:
            logger.warning("Embedding returned None for %d papers. Proceeding in flat/lexical mode.", len(papers))
    except Exception as exc:  # Catch any retry failures
        state["errors"].append(f"Embedding failed: {exc}")
        state["embeddings"] = None
        state["paper_ids"] = paper_ids
        logger.error("Embedding failed after 3 retries: %s", exc)
        return state

    from services.relevance_service import filter_by_relevance

    filtered_papers, filtered_embeddings = await filter_by_relevance(
        state["clean_papers"],
        embeddings,
        state["query"],
    )

    state["clean_papers"] = filtered_papers
    state["embeddings"] = filtered_embeddings
    state["paper_ids"] = [p.paper_id for p in filtered_papers]

    logger.info(
        f"Relevance filter | "
        f"kept={len(filtered_papers)} | "
        f"dropped={len(papers) - len(filtered_papers)} | "
        f"threshold={get_settings().relevance_threshold}"
    )

    # Update local variables for the DB upsert closures below
    papers = filtered_papers
    embeddings = filtered_embeddings
    paper_ids = state["paper_ids"]

    # Store in Qdrant and SQLite concurrently
    async def _store_qdrant():
        if embeddings is None:
            return
            
        try:
            vector_size = embeddings.shape[1] if embeddings is not None else 768
            await asyncio.to_thread(ensure_collection, vector_size)
            payloads = [
                {
                    "paper_id": p.paper_id,
                    "title": p.title,
                    "query_hash": query_hash,
                    "run_id": run_id,
                    "cluster_id": -1,  # Updated after clustering
                }
                for p in papers
            ]
            await asyncio.to_thread(
                upsert_papers, paper_ids, embeddings.tolist(), payloads
            )
        except Exception as exc:
            logger.error("Qdrant upsert failed: %s", exc)
            state["errors"].append(f"Qdrant storage failed: {exc}")

    await _store_qdrant()

    return state
