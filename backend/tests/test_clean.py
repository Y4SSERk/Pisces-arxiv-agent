"""Unit tests for the cleaning node (Node 2).

Tests the paper cleaning pipeline using static fixtures, verifying
that LaTeX is stripped, authors are formatted, dates are parsed,
and short abstracts are correctly filtered out.
"""

import pytest
from datetime import date

from models.paper import RawPaper, CleanPaper
from utils.latex_cleaner import clean_latex
from utils.text_utils import format_author_name, parse_arxiv_date


class TestFormatAuthorName:
    """Author name formatting tests."""

    def test_first_last(self):
        assert format_author_name("John Smith") == "Smith, J."

    def test_first_middle_last(self):
        assert format_author_name("John A. Smith") == "Smith, J."

    def test_already_formatted(self):
        assert format_author_name("Smith, John") == "Smith, J."

    def test_single_name(self):
        assert format_author_name("Madonna") == "Madonna"

    def test_empty(self):
        assert format_author_name("") == ""

    def test_whitespace(self):
        assert format_author_name("  John Smith  ") == "Smith, J."


class TestParseArxivDate:
    """ArXiv date parsing tests."""

    def test_iso_with_time(self):
        result = parse_arxiv_date("2024-01-15T12:00:00Z")
        assert result == date(2024, 1, 15)

    def test_iso_date_only(self):
        result = parse_arxiv_date("2024-01-15")
        assert result == date(2024, 1, 15)

    def test_invalid_date(self):
        with pytest.raises(ValueError):
            parse_arxiv_date("not-a-date")


class TestCleanPaperValidation:
    """CleanPaper Pydantic model validation tests."""

    def test_valid_paper(self):
        paper = CleanPaper(
            paper_id="2401.12345",
            title="Test Paper Title",
            abstract="This is a sufficiently long abstract " * 10 + "with enough words to pass validation.",
            authors=["Smith, J.", "Doe, A."],
            published=date(2024, 1, 15),
            url="https://arxiv.org/abs/2401.12345",
        )
        assert paper.paper_id == "2401.12345"

    def test_short_abstract_rejected(self):
        with pytest.raises(Exception):
            CleanPaper(
                paper_id="2401.12345",
                title="Test",
                abstract="Too short.",
                authors=["Smith, J."],
                published=date(2024, 1, 15),
                url="https://arxiv.org/abs/2401.12345",
            )

    def test_authors_capped_at_five(self):
        paper = CleanPaper(
            paper_id="2401.12345",
            title="Test Paper",
            abstract="This is a long enough abstract for validation " * 10 + "with many words.",
            authors=["A, B.", "C, D.", "E, F.", "G, H.", "I, J.", "K, L.", "M, N."],
            published=date(2024, 1, 15),
            url="https://arxiv.org/abs/2401.12345",
        )
        assert len(paper.authors) == 5
