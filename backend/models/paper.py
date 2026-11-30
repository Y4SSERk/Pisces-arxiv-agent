"""Paper data models used throughout the Pisces pipeline.

``RawPaper`` represents the unprocessed ArXiv API response.
``CleanPaper`` represents a validated, LaTeX-stripped paper ready for embedding.
``EvidenceRecord`` holds structured evidence extracted by LLM.
"""

from datetime import date

from pydantic import BaseModel, HttpUrl, field_validator


class RawPaper(BaseModel):
    """A paper exactly as returned by the ArXiv Atom/RSS API.

    Fields are intentionally loose — cleaning happens in Node 2.
    """

    paper_id: str
    title: str
    abstract: str          # May contain LaTeX markup
    authors: list[str]     # All authors as returned by API
    published: str         # Raw date string from ArXiv
    categories: list[str]  # e.g. ["cs.LG", "stat.ML"] — dropped after cleaning
    url: str


class CleanPaper(BaseModel):
    """A cleaned, validated paper ready for embedding and downstream use.

    LaTeX has been stripped (with metrics preserved), authors are capped,
    and the abstract meets the minimum length requirement.
    """

    paper_id: str          # ArXiv ID, e.g. "2401.12345"
    title: str
    abstract: str          # Cleaned — LaTeX stripped, metrics preserved
    authors: list[str]     # Max 5, formatted as "Last, F."
    published: date        # ISO 8601
    url: HttpUrl           # https://arxiv.org/abs/{paper_id}

    @field_validator("abstract")
    @classmethod
    def abstract_min_length(cls, v: str) -> str:
        """Reject abstracts shorter than 50 words (announcements / errata)."""
        words = v.split()
        if len(words) < 50:
            raise ValueError(f"Abstract too short: {len(words)} words (minimum 50)")
        return v

    @field_validator("authors")
    @classmethod
    def cap_authors(cls, v: list[str]) -> list[str]:
        """Keep at most 5 authors to limit token budget downstream."""
        return v[:5]


class EvidenceRecord(BaseModel):
    """Structured evidence extracted from a paper abstract by LLM.

    Each field must be a concise, structured string representing factual evidence
    derived from the paper, without generating extra prose.
    """

    paper_id: str
    research_problem: str
    research_goal: str
    method_type: str
    model_type: str
    dataset_or_benchmark: str
    evaluation_strategy: str
    main_findings: str
    claimed_advantages: str
    stated_limitations: str
    assumptions: str
    future_work: str
    methodological_family: str
    contribution_type: str
