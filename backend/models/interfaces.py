from abc import ABC, abstractmethod
from typing import Any, Optional

class VectorStoreInterface(ABC):
    @abstractmethod
    def ensure_collection(self) -> None:
        pass

    @abstractmethod
    def upsert_vectors(self, ids: list[str], vectors: list[list[float]], payloads: list[dict[str, Any]]) -> None:
        pass

    @abstractmethod
    def search_by_metadata(self, filter_key: str, filter_val: Any) -> list[dict[str, Any]]:
        pass


class RelationalDBInterface(ABC):
    @abstractmethod
    def log_run(self, run_id: str, query: str, query_hash: str, status: str, paper_count: int) -> None:
        pass

    @abstractmethod
    def cache_review(self, query_hash: str, query_text: str, review_text: str, ttl_hours: int) -> None:
        pass

    @abstractmethod
    def fetch_cached_review(self, query_hash: str) -> Optional[str]:
        pass
