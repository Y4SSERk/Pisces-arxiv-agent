"""Qdrant Cloud vector store service.

Manages a single shared collection ``pisces_papers`` on Qdrant Cloud free tier.
Supports upsert, filtered retrieval by ``query_hash``, and deduplication by
``paper_id``.
"""

import hashlib
import logging
from typing import Any, Optional

from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from config.settings import get_settings
from utils.path_utils import get_data_dir

logger = logging.getLogger(__name__)

# Default vector size. We infer this dynamically from first successful embedding.
VECTOR_SIZE = 768

# Global flag to disable vector mode for the session on failure
VECTOR_SEARCH_ENABLED = True


class QdrantConnectionManager:
    _instance: Optional[QdrantClient] = None

    @classmethod
    def get_client(cls) -> QdrantClient:
        if cls._instance is None:
            settings = get_settings()
            if settings.qdrant_url == "local":
                import time
                retries = 3
                for attempt in range(retries):
                    try:
                        cls._instance = QdrantClient(path=str(get_data_dir() / "local_qdrant"))
                        logger.info("Qdrant mode: persistent local file (local_qdrant)")
                        break
                    except Exception as e:
                        if attempt < retries - 1:
                            logger.warning(f"Qdrant local locked or failed, retrying in 1s... ({e})")
                            time.sleep(1)
                        else:
                            logger.error(f"Qdrant locked after retries. Falling back to temporary in-memory mode: {e}")
                            cls._instance = QdrantClient(location=":memory:")
                            logger.warning("Qdrant mode: fallback :memory:")
            else:
                cls._instance = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
                logger.info(f"Qdrant mode: server {settings.qdrant_url}")
        return cls._instance


def ensure_collection(vector_size: int | None = None) -> None:
    """Create the Qdrant collection if it does not exist.

    Validates vector dimension consistency. If a mismatch occurs or Qdrant fails,
    vector search is disabled for the session (lexical-only mode).
    """
    global VECTOR_SEARCH_ENABLED
    if not VECTOR_SEARCH_ENABLED:
        return

    size = vector_size or VECTOR_SIZE
    settings = get_settings()
    
    try:
        client = QdrantConnectionManager.get_client()
        collections = [c.name for c in client.get_collections().collections]

        if settings.qdrant_collection_name in collections:
            info = client.get_collection(settings.qdrant_collection_name)
            existing_size = info.config.params.vectors.size
            if existing_size != size:
                logger.error(
                    "Qdrant collection vector size mismatch: existing=%d, expected=%d. "
                    "Disabling vector search for this session (Lexical-only mode).",
                    existing_size, size,
                )
                VECTOR_SEARCH_ENABLED = False
            else:
                logger.info("Qdrant collection OK: %s (dim=%d)", settings.qdrant_collection_name, existing_size)
            return

        client.create_collection(
            collection_name=settings.qdrant_collection_name,
            vectors_config=VectorParams(size=size, distance=Distance.COSINE),
        )
        logger.info("Created Qdrant collection: %s (dim=%d)", settings.qdrant_collection_name, size)
    except Exception as exc:
        logger.error("Qdrant failed during initialization: %s. Disabling vector cache (Lexical-only mode).", exc)
        VECTOR_SEARCH_ENABLED = False


def upsert_papers(
    paper_ids: list[str],
    embeddings: list[list[float]],
    payloads: list[dict[str, Any]],
) -> None:
    """Upsert paper embeddings into the shared Qdrant collection.

    Uses ``paper_id`` as the point identifier (hashed to int). Payloads
    include ``query_hash`` for per-run filtering and ``paper_id`` and
    ``title`` for downstream retrieval.

    Args:
        paper_ids: ArXiv paper IDs acting as unique point identifiers.
        embeddings: Corresponding embedding vectors (1024-dim each).
        payloads: Dict payloads with at least ``paper_id``, ``title``,
                  ``query_hash``, and ``run_id``.
    """
    global VECTOR_SEARCH_ENABLED
    if not VECTOR_SEARCH_ENABLED:
        return

    settings = get_settings()
    try:
        client = QdrantConnectionManager.get_client()

        import uuid
        PISCES_NS = uuid.UUID("12345678-1234-5678-1234-567812345678")
        def paper_uuid(paper_id: str) -> str:
            return str(uuid.uuid5(PISCES_NS, paper_id))

        points = [
            PointStruct(
                id=paper_uuid(pid),
                vector=emb,
                payload=payload,
            )
            for pid, emb, payload in zip(paper_ids, embeddings, payloads)
        ]

        client.upsert(
            collection_name=settings.qdrant_collection_name,
            points=points,
        )
        logger.info("Upserted %d points to Qdrant", len(points))
    except Exception as exc:
        logger.error("Qdrant upsert failed: %s. Continuing in degraded mode.", exc)


def search_by_query_hash(query_hash: str, limit: int = 100) -> list[dict[str, Any]]:
    """Retrieve all paper payloads for a given query hash.

    Args:
        query_hash: SHA-256 hash identifying the normalised query.
        limit: Maximum number of results to return.

    Returns:
        List of payload dicts for matching papers.
    """
    global VECTOR_SEARCH_ENABLED
    if not VECTOR_SEARCH_ENABLED:
        return []

    settings = get_settings()
    try:
        client = QdrantConnectionManager.get_client()

        results = client.scroll(
            collection_name=settings.qdrant_collection_name,
            scroll_filter=Filter(
                must=[FieldCondition(key="query_hash", match=MatchValue(value=query_hash))]
            ),
            limit=limit,
        )

        return [point.payload for point in results[0]]
    except Exception as exc:
        logger.error("Qdrant search failed: %s. Continuing in degraded mode.", exc)
        return []


def get_existing_paper_ids() -> set[str]:
    """Return the set of paper_ids already stored in Qdrant.

    Used to skip re-embedding papers from prior runs.

    Returns:
        Set of ArXiv paper ID strings.
    """
    global VECTOR_SEARCH_ENABLED
    if not VECTOR_SEARCH_ENABLED:
        return set()

    settings = get_settings()
    try:
        client = QdrantConnectionManager.get_client()

        existing: set[str] = set()
        offset = None

        while True:
            results, next_offset = client.scroll(
                collection_name=settings.qdrant_collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for point in results:
                pid = point.payload.get("paper_id")
                if pid:
                    existing.add(pid)

            if next_offset is None:
                break
            offset = next_offset

        return existing
    except Exception as exc:
        logger.error("Qdrant existing check failed: %s. Continuing in degraded mode.", exc)
        return set()


from models.interfaces import VectorStoreInterface

class QdrantService(VectorStoreInterface):
    def ensure_collection(self) -> None:
        ensure_collection()

    def upsert_vectors(self, ids: list[str], vectors: list[list[float]], payloads: list[dict[str, Any]]) -> None:
        upsert_papers(ids, vectors, payloads)

    def search_by_metadata(self, filter_key: str, filter_val: Any) -> list[dict[str, Any]]:
        settings = get_settings()
        client = QdrantConnectionManager.get_client()

        results = client.scroll(
            collection_name=settings.qdrant_collection_name,
            scroll_filter=Filter(
                must=[FieldCondition(key=filter_key, match=MatchValue(value=filter_val))]
            ),
            limit=100,
        )
        return [point.payload for point in results[0]]
