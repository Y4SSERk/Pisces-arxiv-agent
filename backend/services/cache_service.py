"""Two-tier query result caching: SQLite (local, fast) → SQLite (remote).

On read: SQLite is checked first (12h TTL). On miss, SQLite is checked.
On write: both layers are updated so the next read hits SQLite immediately.
"""

import logging
from typing import Optional

from config.settings import get_settings
from services.sqlite_cache import get_sqlite_cache
from utils.hash_utils import hash_query

logger = logging.getLogger(__name__)


import json
from models.paper import RawPaper

def check_cache(query: str) -> Optional[dict]:
    """Check for cached synthesis — SQLite first.

    The query is normalised and hashed before lookup.

    Args:
        query: Raw user query string.

    Returns:
        Dict with 'papers' and 'synthesis', or None on miss / expiry.
    """
    sqlite = get_sqlite_cache()
    cached = sqlite.get(query)
    if cached:
        try:
            data = json.loads(cached)
            # Support legacy cache format (list of papers) by returning None so it forces a re-run
            if isinstance(data, list):
                logger.info("Cache hit but it's legacy format (papers only). Forcing re-run to cache synthesis.")
                return None
                
            papers = [RawPaper(**p) for p in data.get("papers", [])]
            synthesis = data.get("synthesis", "")
            logger.info("Cache hit (SQLite) for query: %s", query[:60])
            return {"papers": papers, "synthesis": synthesis}
        except Exception as exc:
            logger.warning("Failed to deserialize cached data: %s", exc)
            return None

    logger.info("Cache miss for query: %s", query[:60])
    return None


def store_in_cache(query: str, papers: list[RawPaper], synthesis: str) -> None:
    """Store raw papers and final synthesis in the cache.

    Args:
        query: Raw user query string (will be normalised + hashed).
        papers: List of RawPaper objects.
        synthesis: Final markdown synthesis string.
    """
    try:
        data = {
            "papers": [p.model_dump(mode="json") for p in papers],
            "synthesis": synthesis
        }
        sqlite = get_sqlite_cache()
        sqlite.set(query, json.dumps(data))
        logger.info("Stored synthesis in cache for query: %s", query[:60])
    except Exception as exc:
        logger.warning("SQLite cache write failed: %s", exc)
