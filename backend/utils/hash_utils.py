"""Query normalisation and SHA-256 hashing for cache key generation.

Ensures that semantically identical queries (e.g. ``"attention transformers"``
and ``"Transformers Attention!"``) resolve to the same cache entry in SQLite.
"""

import hashlib
import re


def normalise_query(query: str) -> str:
    """Normalise a search query for deterministic cache lookup.

    Steps:
        1. Lowercase
        2. Strip punctuation
        3. Collapse whitespace
        4. Sort words alphabetically

    Args:
        query: Raw user query string.

    Returns:
        Normalised, deterministic representation of the query.

    Examples:
        >>> normalise_query("Attention Transformers!")
        'attention transformers'
        >>> normalise_query("transformers   attention")
        'attention transformers'
    """
    query = query.lower()
    query = re.sub(r'[^\w\s]', '', query)   # Strip punctuation
    words = sorted(query.split())            # Sort alphabetically
    return ' '.join(words)


def hash_query(query: str) -> str:
    """Produce a SHA-256 hex digest of a normalised query.

    The query is normalised before hashing, so callers do not need to
    normalise separately.

    Args:
        query: Raw user query string.

    Returns:
        64-character lowercase hex SHA-256 digest.

    Examples:
        >>> hash_query("Attention Transformers!")
        ... # same as hash_query("transformers attention")
    """
    normalised = normalise_query(query)
    return hashlib.sha256(normalised.encode('utf-8')).hexdigest()
