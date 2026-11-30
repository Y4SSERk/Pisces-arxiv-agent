"""Unit tests for query normalisation and SHA-256 hashing.

Verifies that semantically identical queries produce the same hash,
and that the normalisation pipeline (lowercase, strip punctuation,
sort words) is deterministic.
"""

import pytest

from utils.hash_utils import hash_query, normalise_query


class TestNormaliseQuery:
    """Query normalisation tests."""

    def test_lowercase(self):
        assert normalise_query("ATTENTION") == "attention"

    def test_strip_punctuation(self):
        result = normalise_query("attention!")
        assert result == "attention"

    def test_sort_words(self):
        assert normalise_query("transformers attention") == "attention transformers"

    def test_collapse_whitespace(self):
        assert normalise_query("  attention   transformers  ") == "attention transformers"

    def test_combined(self):
        assert normalise_query("Transformers, Attention!") == "attention transformers"

    def test_empty_string(self):
        assert normalise_query("") == ""

    def test_single_word(self):
        assert normalise_query("BERT") == "bert"


class TestHashQuery:
    """SHA-256 hashing tests."""

    def test_deterministic(self):
        h1 = hash_query("attention transformers")
        h2 = hash_query("attention transformers")
        assert h1 == h2

    def test_order_independent(self):
        h1 = hash_query("attention transformers")
        h2 = hash_query("transformers attention")
        assert h1 == h2

    def test_case_independent(self):
        h1 = hash_query("Attention Transformers")
        h2 = hash_query("attention transformers")
        assert h1 == h2

    def test_punctuation_independent(self):
        h1 = hash_query("Attention Transformers!")
        h2 = hash_query("transformers attention")
        assert h1 == h2

    def test_hash_length(self):
        h = hash_query("test query")
        assert len(h) == 64  # SHA-256 hex digest

    def test_hash_is_hex(self):
        h = hash_query("test")
        assert all(c in "0123456789abcdef" for c in h)
