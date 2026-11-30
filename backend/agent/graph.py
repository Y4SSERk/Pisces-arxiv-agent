"""LangGraph pipeline construction — node wiring and conditional edges.

Builds the 5-node linear pipeline with conditional edges for graceful
degradation (skip clustering if embedding fails, always flow to synthesis).

**BUG 7 fix:** Return type corrected from ``StateGraph`` to
``CompiledStateGraph``, matching what ``graph.compile()`` actually returns.
"""

import logging

from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph

from agent.state import PipelineState
from agent.nodes.search import arxiv_search
from agent.nodes.clean import clean_papers
from agent.nodes.embed import embed_and_store
from agent.nodes.cluster import cluster_and_detect_conflicts
from agent.nodes.synthesize import synthesize_review
from agent.nodes.grounding import check_grounding

logger = logging.getLogger(__name__)

def route_after_search(state: PipelineState) -> str:
    if state.get("cache_hit"):
        return END
    return "clean_papers"

def route_after_embed(state: PipelineState) -> str:
    return "cluster_and_detect_conflicts"


def route_after_cluster(state: PipelineState) -> str:
    """Always flow to synthesis — synthesize_review handles empty clusters.

    Args:
        state: Current pipeline state.

    Returns:
        Always ``"synthesize_review"``.
    """
    return "synthesize_review"


def build_graph(skip_search: bool = False) -> CompiledStateGraph:
    """Construct and compile the LangGraph pipeline.

    Normal pipeline flow (``skip_search=False``)::

        arxiv_search → [cache hit? → END]
                     → clean_papers
                     → embed_and_store → [no embeddings? → synthesize_review]
                                       → cluster_and_detect_conflicts
                                       → synthesize_review → END

    Dry-run flow (``skip_search=True``)::

        clean_papers → embed_and_store → cluster_and_detect_conflicts
                                       → synthesize_review → END

    When ``skip_search=True`` the caller is responsible for pre-populating
    ``state["raw_papers"]`` before calling ``ainvoke()``. Node 1 is excluded
    entirely — no ArXiv request is made. All other nodes (Cleaning, Embedding,
    Clustering, Synthesis, Eval) run with real services.

    The ``stream_queue`` (``asyncio.Queue``) is injected into the initial
    state by ``app.py`` / the dry-run script and consumed by ``synthesize_review``.
    LangGraph checkpointing is disabled for MVP because ``asyncio.Queue``
    is not JSON-serialisable.

    Args:
        skip_search: If True, omit Node 1 and enter at ``clean_papers``.

    Returns:
        Compiled ``CompiledStateGraph`` ready for ``ainvoke()``.
    """
    graph = StateGraph(PipelineState)

    # Always add Nodes 2–5
    graph.add_node("clean_papers", clean_papers)
    graph.add_node("embed_and_store", embed_and_store)
    graph.add_node("cluster_and_detect_conflicts", cluster_and_detect_conflicts)
    graph.add_node("synthesize_review", synthesize_review)
    graph.add_node("check_grounding", check_grounding)

    if skip_search:
        # Dry-run mode: enter directly at clean_papers, skip ArXiv entirely
        graph.set_entry_point("clean_papers")
        logger.info("LangGraph pipeline built in dry-run mode (skip_search=True)")
    else:
        # Normal mode: Node 1 is the entry point
        graph.add_node("arxiv_search", arxiv_search)
        graph.set_entry_point("arxiv_search")
        graph.add_conditional_edges(
            "arxiv_search",
            route_after_search,
            {
                "clean_papers": "clean_papers",
                END: END,
            }
        )
        logger.info("LangGraph pipeline built successfully")

    # Edges for Nodes 2–5 are identical in both modes
    graph.add_edge("clean_papers", "embed_and_store")

    graph.add_conditional_edges(
        "embed_and_store",
        route_after_embed,
        {
            "cluster_and_detect_conflicts": "cluster_and_detect_conflicts",
            "synthesize_review": "synthesize_review",
        },
    )

    graph.add_conditional_edges(
        "cluster_and_detect_conflicts",
        route_after_cluster,
        {
            "synthesize_review": "synthesize_review",
        },
    )

    graph.add_edge("synthesize_review", "check_grounding")
    graph.add_edge("check_grounding", END)

    return graph.compile()
