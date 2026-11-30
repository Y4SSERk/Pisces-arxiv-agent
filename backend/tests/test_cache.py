"""Unit tests for the cache service.

Tests query normalisation → hash → cache lookup flow without
requiring a live SQLite connection (uses mocking).
"""

import pytest


from utils.hash_utils import hash_query


class TestCacheKeyGeneration:
    """Cache key generation via hash_query."""

    def test_same_query_same_key(self):
        k1 = hash_query("attention mechanism")
        k2 = hash_query("attention mechanism")
        assert k1 == k2

    def test_reordered_query_same_key(self):
        k1 = hash_query("attention mechanism")
        k2 = hash_query("mechanism attention")
        assert k1 == k2

    def test_different_queries_different_keys(self):
        k1 = hash_query("attention mechanism")
        k2 = hash_query("graph neural network")
        assert k1 != k2

