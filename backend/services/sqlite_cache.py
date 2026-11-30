"""SQLite-backed cache for ArXiv query results with TTL support.

Provides a fast local cache layer (cache/cache.db) that sits in front of
the SQLite remote cache. TTL defaults to 12h. On cache miss the caller
should try SQLite, then run the full pipeline.

Usage::

    from services.sqlite_cache import SQLiteCache
    cache = SQLiteCache()
    review = cache.get("my query")   # None on miss / expiry
    cache.set("my query", review_text)
"""

import hashlib
import logging
import sqlite3
import time
from pathlib import Path
from typing import Optional

from utils.path_utils import get_data_dir

logger = logging.getLogger(__name__)

# Place the SQLite file inside <DATA_DIR>/cache
_DB_DIR = get_data_dir() / "cache"
_DB_PATH = _DB_DIR / "cache.db"
_DEFAULT_TTL_SECONDS = 12 * 3600  # 12 hours


def _normalise(query: str) -> str:
    """Lowercase + strip + sort words for stable cache keys."""
    import re
    q = query.lower()
    q = re.sub(r"[^\w\s]", "", q)
    return " ".join(sorted(q.split()))


def _query_hash(query: str) -> str:
    return hashlib.sha256(_normalise(query).encode()).hexdigest()


class SQLiteCache:
    """Thread-safe SQLite cache for completed review texts.

    The database file is created on first use. TTL is checked on read;
    expired rows are left in place and cleaned up lazily on next write.
    """

    def __init__(self, db_path: Path = _DB_PATH, ttl_seconds: int = _DEFAULT_TTL_SECONDS) -> None:
        self._path = db_path
        self._ttl = ttl_seconds
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self._path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            try:
                conn.execute("DROP TABLE IF EXISTS reviews")
            except sqlite3.OperationalError:
                pass
            conn.execute("""
                CREATE TABLE IF NOT EXISTS papers_cache (
                    query_hash TEXT PRIMARY KEY,
                    query_text TEXT NOT NULL,
                    papers_json TEXT NOT NULL,
                    expires_at REAL NOT NULL
                )
            """)
            conn.commit()
        logger.debug("SQLite cache initialised at %s", self._path)

    def get(self, query: str) -> Optional[str]:
        """Return cached review text, or None on miss / expiry.

        Args:
            query: Raw user query string.

        Returns:
            Review text if found and not expired, else ``None``.
        """
        h = _query_hash(query)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT papers_json, expires_at FROM papers_cache WHERE query_hash = ?", (h,)
            ).fetchone()
        if row is None:
            logger.debug("SQLite cache miss for %s", query[:50])
            return None
        if time.time() > row["expires_at"]:
            logger.info("SQLite cache expired for %s", query[:50])
            return None
        logger.info("SQLite cache hit for %s", query[:50])
        return row["papers_json"]

    def set(self, query: str, review_text: str) -> None:
        """Store a review in the cache with TTL.

        Args:
            query: Raw user query string.
            review_text: Completed review markdown.
        """
        h = _query_hash(query)
        expires_at = time.time() + self._ttl
        with self._connect() as conn:
            conn.execute(
                """INSERT OR REPLACE INTO papers_cache
                   (query_hash, query_text, papers_json, expires_at)
                   VALUES (?, ?, ?, ?)""",
                (h, query, review_text, expires_at),
            )
            conn.commit()
        logger.info("SQLite cache stored review for %s (TTL=%ds)", query[:50], self._ttl)

    def clear_expired(self) -> int:
        """Delete all expired rows. Returns count of rows deleted."""
        now = time.time()
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM papers_cache WHERE expires_at < ?", (now,))
            conn.commit()
            deleted = cur.rowcount
        if deleted:
            logger.info("SQLite cache: purged %d expired entries", deleted)
        return deleted


# Module-level singleton
_CACHE: Optional[SQLiteCache] = None


def get_sqlite_cache() -> SQLiteCache:
    """Return the process-level SQLiteCache singleton."""
    global _CACHE
    if _CACHE is None:
        _CACHE = SQLiteCache()
    return _CACHE
