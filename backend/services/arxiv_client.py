"""ArXiv Atom/RSS API client.

Queries ArXiv's public API, parses the Atom XML response into ``RawPaper``
objects, and respects the published rate policy (3-second delay between
paginated fetches).
"""

import asyncio
import logging
from typing import Optional

import httpx
import xmltodict
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type

from config.settings import get_settings
from models.paper import RawPaper

logger = logging.getLogger(__name__)

ARXIV_API_URL = "https://export.arxiv.org/api/query"
PAGE_SIZE = 25
REQUEST_TIMEOUT = 20.0
MAX_RETRIES = 3
RATE_DELAY_SECONDS = 3.0


def _parse_entry(entry: dict) -> Optional[RawPaper]:
    """Parse a single Atom feed entry into a ``RawPaper``.

    Args:
        entry: Dict from ``xmltodict`` representing one ``<entry>`` element.

    Returns:
        ``RawPaper`` if parsing succeeds, ``None`` on malformed entries.
    """
    try:
        # Extract paper ID from the Atom id URL
        raw_id: str = entry.get("id", "")
        paper_id = raw_id.split("/abs/")[-1] if "/abs/" in raw_id else raw_id

        # Authors can be a single dict or a list of dicts
        raw_authors = entry.get("author", [])
        if isinstance(raw_authors, dict):
            raw_authors = [raw_authors]
        authors = [a.get("name", "Unknown") for a in raw_authors]

        # Categories can be a single dict or a list
        raw_cats = entry.get("arxiv:primary_category", {})
        if isinstance(raw_cats, dict):
            raw_cats = [raw_cats]
        categories = [c.get("@term", "") for c in raw_cats if c.get("@term")]

        # Also grab secondary categories
        cats2 = entry.get("category", [])
        if isinstance(cats2, dict):
            cats2 = [cats2]
        for c in cats2:
            term = c.get("@term", "")
            if term and term not in categories:
                categories.append(term)

        return RawPaper(
            paper_id=paper_id.strip(),
            title=entry.get("title", "").strip(),
            abstract=entry.get("summary", "").strip(),
            authors=authors,
            published=entry.get("published", ""),
            categories=categories,
            url=raw_id.strip(),
        )
    except Exception as exc:
        logger.warning("Failed to parse ArXiv entry: %s", exc)
        return None


@retry(
    wait=wait_exponential(multiplier=1, min=10, max=60),
    stop=stop_after_attempt(4),
    retry=retry_if_exception_type((httpx.ReadTimeout, httpx.HTTPStatusError)),
    before_sleep=lambda retry_state: logger.warning(
        "ArXiv request failed (%s) — retrying in %ds (attempt %d/4)...",
        type(retry_state.outcome.exception()).__name__,
        round(retry_state.next_action.sleep),
        retry_state.attempt_number,
    ),
)
async def _fetch_arxiv_page(client: httpx.AsyncClient, query: str, start: int, fetch_size: int) -> list[RawPaper]:
    # ``query`` is expected to be a fully-formed ArXiv search expression
    # (e.g. ``(ti:"speculative decoding" OR abs:"speculative decoding") AND cat:cs.CL``).
    # The caller (search node) is responsible for reformulating the raw user query.
    params = {
        "search_query": query,
        "start": start,
        "max_results": fetch_size,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }
    logger.info("Fetching ArXiv results start=%d size=%d", start, fetch_size)
    response = await client.get(ARXIV_API_URL, params=params)
    response.raise_for_status()

    parsed = xmltodict.parse(response.text)
    feed = parsed.get("feed", {})
    entries = feed.get("entry", [])
    if isinstance(entries, dict):
        entries = [entries]

    page_papers = []
    for entry in entries:
        paper = _parse_entry(entry)
        if paper:
            page_papers.append(paper)
    return page_papers


async def search_arxiv(
    query: str,
    max_results: int = 25,
) -> list[RawPaper]:
    """Fetch papers from the ArXiv API for the given query.

    Paginates through results with ``asyncio.sleep(5)`` between
    fetches as required by ArXiv's rate policy. Uses ``httpx`` with
    automatic retries on transient failures.

    Args:
        query: Search query string (ArXiv search_query format).
        max_results: Maximum total papers to return.

    Returns:
        List of ``RawPaper`` objects parsed from the Atom feed.
    """
    papers: list[RawPaper] = []
    start = 0
    seen_ids: set[str] = set()

    transport = httpx.AsyncHTTPTransport(retries=MAX_RETRIES)
    timeout = httpx.Timeout(
        connect=10.0,
        read=60.0,
        write=10.0,
        pool=10.0,
    )
    headers = {
        "User-Agent": "PiscesResearchAgent/1.0 (mailto:yasser@example.com) httpx/0.28.1"
    }
    async with httpx.AsyncClient(transport=transport, timeout=timeout, headers=headers, follow_redirects=True) as client:
        while start < max_results:
            fetch_size = min(PAGE_SIZE, max_results - start)

            try:
                page_papers = await _fetch_arxiv_page(client, query, start, fetch_size)
            except httpx.HTTPStatusError as exc:
                # Handle rate limiting (429) with a pause and retry
                if exc.response.status_code == 429:
                    logger.warning("ArXiv rate limited (429). Waiting 30 seconds before retry...")
                    await asyncio.sleep(30)
                    # retry the same page without breaking the loop
                    continue
                else:
                    logger.error("ArXiv API request failed: %s", exc)
                    if exc.response.status_code in (400, 500):
                        raise
                    break

            if not page_papers:
                logger.info("No more entries from ArXiv at start=%d", start)
                break

            for paper in page_papers:
                if paper.paper_id not in seen_ids:
                    seen_ids.add(paper.paper_id)
                    papers.append(paper)

            start += fetch_size

            # Respect ArXiv rate policy
            if start < max_results:
                await asyncio.sleep(get_settings().arxiv_request_delay_sec)

    logger.info("Fetched %d papers from ArXiv for query: %s", len(papers), query)
    return papers
