"""Node 1: ArXiv Search — fetch papers from the ArXiv API.

Thin orchestrator that delegates to ``services.arxiv_client`` and
``services.cache_service``. Checks cache before making any live API call.

Enhancement: The raw user query is first reformulated by Gemini into a
clean list of keywords. These keywords are deterministically built into 
a safe ArXiv boolean query. It includes strict validation and fallback 
mechanisms to avoid 400/500 ArXiv errors.
"""

import asyncio
import logging
import httpx

from agent.state import PipelineState
from config.settings import get_settings
from services.arxiv_client import search_arxiv
from services.cache_service import check_cache
from services.llm_service import llm_complete
from utils.hash_utils import hash_query

logger = logging.getLogger(__name__)

ARXIV_API_URL = "https://export.arxiv.org/api/query"

# ---------------------------------------------------------------------------
# Keyword Extraction via Gemini
# ---------------------------------------------------------------------------

_KEYWORD_SYSTEM = (
    "You are an expert at extracting search keywords. "
    "Extract 3 to 7 core keywords or exact phrases from the user's topic. "
    "DO NOT use boolean operators (AND, OR, NOT). DO NOT use parentheses. "
    "Output ONLY the keywords separated by spaces. "
    "Example: transformer language models attention"
)

_KEYWORD_TEMPLATE = """\
Extract keywords for this research topic.
Rules:
1. Output ONLY keywords (3-7 words max).
2. NO boolean operators (AND, OR).
3. NO parentheses.
4. Separate words by spaces.

Research topic: {query}
"""

async def _extract_keywords(query: str) -> str:
    """Use Gemini to extract a safe list of keywords.

    Args:
        query: Raw user query string.

    Returns:
        Space-separated keywords string.
    """
    prompt = _KEYWORD_TEMPLATE.replace("{query}", query)
    try:
        keywords = await asyncio.wait_for(
            llm_complete(
                prompt,
                system_prompt=_KEYWORD_SYSTEM,
                node="search_keywords",
                temperature=0.0,
                max_tokens=50,
            ),
            timeout=15,
        )
        if not keywords:
            logger.warning("Keyword extraction returned empty/None — using raw query")
            return query
            
        # Clean the output
        keywords = keywords.strip().replace("\n", " ").replace('"', "").replace("'", "")
        logger.info("LLM Original Keyword Output: %r", keywords)
        return keywords
    except Exception as exc:
        logger.warning("Keyword extraction failed (%s) — using raw query", exc)
        return query


# ---------------------------------------------------------------------------
# Deterministic Query Builder & Validator
# ---------------------------------------------------------------------------

def _build_deterministic_query(keywords_str: str) -> str:
    """Convert space-separated keywords into a safe ArXiv query."""
    words = [w.strip() for w in keywords_str.split() if w.strip()]
    if not words:
        return ""
    
    return " AND ".join(f'all:"{w}"' for w in words)

def _validate_and_fix_query(query: str, fallback_query: str) -> str:
    """Reject or fix unbalanced parentheses, trailing operators, or empty queries."""
    if not query or not query.strip():
        logger.warning("Query validation failed: Empty query")
        return fallback_query
        
    # Check for unbalanced parentheses
    if query.count('(') != query.count(')'):
        logger.warning("Query validation failed: Unbalanced parentheses in %r", query)
        return fallback_query
        
    # Check for trailing operators
    q_upper = query.strip().upper()
    if q_upper.endswith(" AND") or q_upper.endswith(" OR") or q_upper.endswith(" NOT"):
        logger.warning("Query validation failed: Trailing operator in %r", query)
        return fallback_query
        
    return query

def _build_fallback_query(query: str) -> str:
    """Build a simple but robust fallback ArXiv query."""
    # Strip any bad characters from raw user query
    clean = query.replace('"', '').replace('(', '').replace(')', '')
    return f'all:"{clean}"'


# ---------------------------------------------------------------------------
# Query validation: probe ArXiv for result count before full fetch
# ---------------------------------------------------------------------------

async def _probe_result_count(arxiv_query: str) -> int:
    """Make a lightweight ArXiv probe (max_results=1) to get totalResults."""
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            response = await client.get(
                ARXIV_API_URL,
                params={"search_query": arxiv_query, "start": 0, "max_results": 1},
            )
            logger.info("Probe HTTP Response Code: %d for query %r", response.status_code, arxiv_query[:80])
            response.raise_for_status()
            import xmltodict
            feed = xmltodict.parse(response.text).get("feed", {})
            total = int(feed.get("opensearch:totalResults", 0))
            logger.info("Probe: query=%r → %d total results", arxiv_query[:80], total)
            return total
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        logger.error("Probe failed with HTTP %d for query: %r", status, arxiv_query)
        if status in (400, 500):
            return -2  # Signal to fallback immediately
        return -1
    except Exception as exc:
        logger.warning("Probe failed (%s) — assuming results exist", exc)
        return -1  


# ---------------------------------------------------------------------------
# Node entry point
# ---------------------------------------------------------------------------

async def arxiv_search(state: PipelineState) -> PipelineState:
    query = state["query"]
    max_results = state["max_results"]

    logger.info("Node 1 — Searching ArXiv for: %s (max %d)", query, max_results)

    try:
        cached_data = check_cache(query)
        if cached_data is not None:
            state["cache_hit"] = True
            state["raw_papers"] = cached_data["papers"]
            logger.info("Cache hit — bypassing pipeline and streaming cached synthesis")
            
            queue = state.get("stream_queue")
            if queue:
                await queue.put(cached_data["synthesis"])
                await queue.put(None)  # Signal end of stream
                
            return state
    except Exception as exc:
        logger.warning("Cache check failed: %s", exc)

    # 1. Extract keywords via LLM
    keywords = await _extract_keywords(query)
    
    # 2. Build deterministic query
    arxiv_query = _build_deterministic_query(keywords)
    fallback_query = _build_fallback_query(query)
    
    # 3. Validate query
    arxiv_query = _validate_and_fix_query(arxiv_query, fallback_query)
    
    logger.info("Final Compiled Query sent to ArXiv: %r", arxiv_query)

    # 4. Probe ArXiv
    total = await _probe_result_count(arxiv_query)
    
    # 5. Fallback logic
    if total in (0, -2):
        reason = "0 results" if total == 0 else "HTTP 400/500 error"
        logger.warning("Query probe returned %s: %r — falling back", reason, arxiv_query)
        state["errors"].append(f"ℹ️ Refined query failed ({reason}) — using fallback.")
        
        arxiv_query = fallback_query
        logger.info("Using Fallback Query: %r", arxiv_query)
        
        await asyncio.sleep(get_settings().arxiv_request_delay_sec)
        total = await _probe_result_count(arxiv_query)
        
        if total in (0, -2):
            state["errors"].append(f"ArXiv returned 0 results or failed for '{query}'.")
            state["raw_papers"] = []
            state["arxiv_query"] = arxiv_query  # type: ignore
            logger.error("Zero results/fail even with fallback query: %r", arxiv_query)
            return state

    state["arxiv_query"] = arxiv_query  # type: ignore
    
    # 6. Full Fetch with exception handling for 400/500
    await asyncio.sleep(get_settings().arxiv_request_delay_sec)
    try:
        raw_papers = await search_arxiv(arxiv_query, max_results=max_results)
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        logger.error("ArXiv full fetch failed with HTTP %d: %r", status, arxiv_query)
        if status in (400, 500) and arxiv_query != fallback_query:
            logger.warning("Falling back to raw query due to HTTP %d", status)
            arxiv_query = fallback_query
            state["arxiv_query"] = arxiv_query  # type: ignore
            await asyncio.sleep(get_settings().arxiv_request_delay_sec)
            try:
                raw_papers = await search_arxiv(arxiv_query, max_results=max_results)
            except Exception as e2:
                state["errors"].append(f"Fallback ArXiv search failed: {e2}")
                state["raw_papers"] = []
                return state
        else:
            state["errors"].append(f"ArXiv search failed: {exc}")
            state["raw_papers"] = []
            return state
    except Exception as exc:
        state["errors"].append(f"ArXiv search failed: {exc}")
        state["raw_papers"] = []
        logger.error("ArXiv search failed: %s", exc)
        return state

    if not raw_papers:
        if total > 0:
            logger.warning("Empty result after probe – waiting 30s before retry")
            await asyncio.sleep(30)
            try:
                raw_papers = await search_arxiv(arxiv_query, max_results=max_results)
            except Exception:
                pass
                
        if not raw_papers:
            state["errors"].append("ArXiv returned 0 papers. Possible rate limit.")
            state["raw_papers"] = []
            return state

    state["raw_papers"] = raw_papers
    # Cache storing is now moved to the END of the pipeline in synthesize.py!
        
    logger.info("Node 1 complete — %d papers ready", len(raw_papers))
    return state
