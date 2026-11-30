"""Unit tests for utils/token_utils.py."""
from utils.token_utils import count_tokens, select_papers_within_budget, GROQ_MAX_PROMPT_TOKENS


def test_count_tokens_basic():
    assert count_tokens("hello world") == 2

def test_all_papers_fit():
    papers = [{"paper_id": str(i), "title": "T", "abstract": "Short abstract."} for i in range(2)]
    assert len(select_papers_within_budget(papers, prompt_overhead_tokens=100)) == 2

def test_drops_oversized_papers():
    papers = [{"paper_id": str(i), "title": "T", "abstract": "word " * 2000} for i in range(6)]
    result = select_papers_within_budget(papers, prompt_overhead_tokens=500)
    total = sum(count_tokens(f"{p['title']} {p['abstract']}") for p in result)
    assert total <= GROQ_MAX_PROMPT_TOKENS - 500

def test_skips_long_keeps_short():
    papers = [
        {"paper_id": "1", "title": "T", "abstract": "Short abstract."},
        {"paper_id": "2", "title": "T", "abstract": "word " * 5000},
        {"paper_id": "3", "title": "T", "abstract": "Short abstract."},
    ]
    ids = [p["paper_id"] for p in select_papers_within_budget(papers, prompt_overhead_tokens=100)]
    assert "1" in ids and "2" not in ids and "3" in ids

def test_empty_input():
    assert select_papers_within_budget([], prompt_overhead_tokens=100) == []

def test_higher_overhead_fits_fewer_papers():
    papers = [{"paper_id": str(i), "title": "T", "abstract": "word " * 100} for i in range(20)]
    low = select_papers_within_budget(papers, prompt_overhead_tokens=100)
    high = select_papers_within_budget(papers, prompt_overhead_tokens=5000)
    assert len(low) >= len(high)
