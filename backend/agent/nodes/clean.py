"""Node 2: Clean Papers — preprocess raw ArXiv papers for downstream use.

Applies the preserve-then-strip LaTeX pipeline, normalises text fields,
formats author names, filters short abstracts, deduplicates by paper ID,
and validates each paper through the ``CleanPaper`` Pydantic model.
"""

import logging
from datetime import date

from agent.state import PipelineState
from models.paper import CleanPaper
from utils.latex_cleaner import clean_latex
from utils.text_utils import (
    format_author_name,
    normalise_whitespace,
    parse_arxiv_date,
    strip_html_entities,
)

logger = logging.getLogger(__name__)


async def clean_papers(state: PipelineState) -> PipelineState:
    """Clean and filter raw papers from ArXiv.

    Args:
        state: Pipeline state with ``raw_papers``.

    Returns:
        State updated with ``clean_papers``.
    """
    if not state.get("raw_papers"):
        state["clean_papers"] = []
        return state

    raw_papers = state.get("raw_papers", [])
    logger.info("Node 2 — Cleaning %d raw papers", len(raw_papers))

    cleaned: list[CleanPaper] = []
    seen_ids: set[str] = set()

    for raw in raw_papers:
        # Deduplicate
        if raw.paper_id in seen_ids:
            continue
        seen_ids.add(raw.paper_id)

        try:
            # Clean title and abstract
            title = normalise_whitespace(strip_html_entities(clean_latex(raw.title)))
            abstract = normalise_whitespace(strip_html_entities(clean_latex(raw.abstract)))

            # Format authors
            authors = [format_author_name(a) for a in raw.authors[:5]]

            # Parse date
            published = parse_arxiv_date(raw.published)

            # Build canonical URL
            url = f"https://arxiv.org/abs/{raw.paper_id}"

            # Validate through Pydantic (enforces min abstract length)
            paper = CleanPaper(
                paper_id=raw.paper_id,
                title=title,
                abstract=abstract,
                authors=authors,
                published=published,
                url=url,
            )
            cleaned.append(paper)

        except Exception as exc:
            logger.warning(
                "Dropped paper %s during cleaning: %s", raw.paper_id, exc
            )

    state["clean_papers"] = cleaned
    logger.info("Cleaned %d papers (dropped %d)", len(cleaned), len(raw_papers) - len(cleaned))
    return state
