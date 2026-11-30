"""Unit tests for the LaTeX cleaning pipeline.

Verifies that the preserve-then-strip approach correctly handles:
- Percentage metrics in math mode
- Complexity notation
- Greek letter commands
- LaTeX environments
- Display and inline math
- Command arguments
- Whitespace normalisation
"""

import pytest

from utils.latex_cleaner import clean_latex


class TestPreserveMetrics:
    """Stage 1: Metric preservation from math expressions."""

    def test_percentage_in_math(self):
        assert "15%" in clean_latex(r"achieves $15\%$ improvement")

    def test_decimal_percentage(self):
        assert "3.5%" in clean_latex(r"only $3.5\%$ degradation")

    def test_complexity_notation(self):
        result = clean_latex(r"runs in $O(n^2)$ time")
        assert "O(n^2)" in result

    def test_multiple_metrics(self):
        text = r"improves by $12\%$ with $O(n \log n)$ complexity"
        result = clean_latex(text)
        assert "12%" in result


class TestGreekLetters:
    """Stage 1: Greek letter conversion."""

    def test_alpha(self):
        assert "α" in clean_latex(r"the \alpha parameter")

    def test_beta(self):
        assert "β" in clean_latex(r"with \beta = 0.5")

    def test_sigma(self):
        assert "σ" in clean_latex(r"standard deviation \sigma")

    def test_multiple_greek(self):
        result = clean_latex(r"\alpha and \beta values")
        assert "α" in result
        assert "β" in result


class TestStripLatex:
    """Stage 2: LaTeX structure removal."""

    def test_inline_math_removed(self):
        result = clean_latex(r"the value $x \in \mathbb{R}$")
        assert "$" not in result
        assert "\\mathbb" not in result

    def test_display_math_removed(self):
        result = clean_latex(r"equation $$E = mc^2$$ shows")
        assert "$$" not in result

    def test_environment_removed(self):
        result = clean_latex(r"text \begin{equation}x=1\end{equation} more text")
        assert "\\begin" not in result
        assert "\\end" not in result

    def test_command_keeps_argument(self):
        result = clean_latex(r"this is \textbf{important} text")
        assert "important" in result
        assert "\\textbf" not in result

    def test_bare_command_removed(self):
        result = clean_latex(r"some \noindent text here")
        assert "\\noindent" not in result
        assert "text here" in result

    def test_orphaned_braces_removed(self):
        result = clean_latex(r"text { with } braces")
        assert "{" not in result
        assert "}" not in result


class TestWhitespaceNormalisation:
    """Stage 3: Whitespace collapse."""

    def test_multiple_spaces_collapsed(self):
        result = clean_latex("too   many    spaces")
        assert result == "too many spaces"

    def test_newlines_collapsed(self):
        result = clean_latex("line one\n\n\nline two")
        assert result == "line one line two"

    def test_leading_trailing_stripped(self):
        result = clean_latex("  padded text  ")
        assert result == "padded text"


class TestFullPipeline:
    """End-to-end cleaning tests combining all stages."""

    def test_real_abstract_snippet(self):
        text = (
            r"We propose a method that achieves $15\%$ improvement "
            r"over the baseline with \textbf{linear} complexity $O(n)$. "
            r"The \alpha parameter controls regularization."
        )
        result = clean_latex(text)
        assert "15%" in result
        assert "linear" in result
        assert "α" in result
        assert "$" not in result
        assert "\\" not in result

    def test_empty_string(self):
        assert clean_latex("") == ""

    def test_no_latex(self):
        text = "Plain text with no LaTeX at all"
        assert clean_latex(text) == text
