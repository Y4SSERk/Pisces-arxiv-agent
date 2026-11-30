"""Rubric dimension definitions and scoring schema for evaluation.

Defines the five evaluation dimensions used by the LLM-as-judge harness.
These are the authoritative definitions — the prompt template in
``prompts/eval_judge.txt`` mirrors these.
"""

from pydantic import BaseModel, Field
from typing import Optional


class DimensionScore(BaseModel):
    """Score and justification for a single evaluation dimension."""

    score: Optional[int] = Field(None, ge=1, le=5)
    justification: str = ""


class EvalResult(BaseModel):
    """Complete evaluation result across all five dimensions."""

    coverage: DimensionScore = Field(
        default_factory=DimensionScore,
        description="Are all major themes from the paper set represented?",
    )
    accuracy: DimensionScore = Field(
        default_factory=DimensionScore,
        description="Are all claims grounded in the provided abstracts?",
    )
    coherence: DimensionScore = Field(
        default_factory=DimensionScore,
        description="Is the review well-structured and logically connected?",
    )
    conflict_quality: DimensionScore = Field(
        default_factory=DimensionScore,
        description="Are detected conflicts described accurately and specifically?",
    )
    citation_quality: DimensionScore = Field(
        default_factory=DimensionScore,
        description="Are citations present, correctly formatted, placed at correct claims?",
    )
    overall: Optional[float] = Field(
        None,
        description="Average of all non-null dimension scores.",
    )

    def compute_overall(self) -> float:
        """Compute the overall score as the mean of non-null dimensions.

        Returns:
            Float average score (1.0–5.0).
        """
        scores = [
            d.score for d in [
                self.coverage, self.accuracy, self.coherence,
                self.conflict_quality, self.citation_quality,
            ]
            if d.score is not None
        ]
        if not scores:
            return 0.0
        self.overall = round(sum(scores) / len(scores), 2)
        return self.overall


# Rubric definitions for reference / display
RUBRIC = {
    "coverage": {
        "name": "Coverage",
        "question": "Are all major themes from the paper set represented?",
        "scale": {
            1: "Major themes entirely missing",
            2: "Significant gaps in theme coverage",
            3: "Most themes covered, some gaps",
            4: "Nearly all themes represented",
            5: "All themes comprehensively covered",
        },
    },
    "accuracy": {
        "name": "Accuracy",
        "question": "Are all claims grounded in the provided abstracts?",
        "scale": {
            1: "Hallucinations present",
            2: "Multiple unsupported claims",
            3: "Mostly grounded, minor unsupported claims",
            4: "Nearly all claims grounded",
            5: "Fully grounded in provided abstracts",
        },
    },
    "coherence": {
        "name": "Coherence",
        "question": "Is the review well-structured and logically connected?",
        "scale": {
            1: "Incoherent, disjointed paragraphs",
            2: "Loosely connected, poor structure",
            3: "Readable but awkward transitions",
            4: "Well-structured with minor issues",
            5: "Publication-ready logical flow",
        },
    },
    "conflict_quality": {
        "name": "Conflict Quality",
        "question": "Are detected conflicts described accurately and specifically?",
        "scale": {
            1: "Conflicts vague, incorrectly attributed, or fabricated",
            2: "Conflicts partially described",
            3: "Conflicts noted but lacking specificity",
            4: "Conflicts specific and mostly correct",
            5: "Precise, correctly attributed, neutrally presented",
        },
    },
    "citation_quality": {
        "name": "Citation Quality",
        "question": "Are citations present, correctly formatted, placed at correct claims?",
        "scale": {
            1: "Missing or incorrect citations",
            2: "Some citations present but inconsistent",
            3: "Present but inconsistent or misplaced",
            4: "Mostly correct with minor issues",
            5: "Every major claim correctly cited",
        },
    },
}
