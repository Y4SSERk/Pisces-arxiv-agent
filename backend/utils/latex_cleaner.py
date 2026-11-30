"""Preserve-then-strip LaTeX cleaning pipeline.

ArXiv abstracts contain LaTeX markup that corrupts embedding representations.
A naive stripper erases numbers inside math (``$15\\%$`` → ``% improvement``).
This module applies a three-stage approach:

1. **Preserve** readable content from known math patterns (percentages, complexity notation, Greek letters).
2. **Strip** all remaining LaTeX structure (environments, display math, commands, braces).
3. **Normalise** whitespace.
"""

import regex as re  # Unicode-aware regex


# ---------------------------------------------------------------------------
# Stage 1: Preserve readable content from math before stripping
# ---------------------------------------------------------------------------
PRESERVE_PATTERNS: list[tuple[str, str]] = [
    (r'\$(\d+(?:\.\d+)?)\s*\\%\$', r'\1%'),            # $15\%$ → 15%
    (r'\$O\(([^)]+)\)\$', r'O(\1)'),                    # $O(n^2)$ → O(n^2)
    (r'\\alpha', 'α'),
    (r'\\beta', 'β'),
    (r'\\gamma', 'γ'),
    (r'\\delta', 'δ'),
    (r'\\epsilon', 'ε'),
    (r'\\sigma', 'σ'),
    (r'\\mu', 'μ'),
    (r'\\lambda', 'λ'),
    (r'\\theta', 'θ'),
    (r'\\pi', 'π'),
    (r'\\omega', 'ω'),
    (r'\\tau', 'τ'),
    (r'\\phi', 'φ'),
    (r'\\rho', 'ρ'),
    (r'\\eta', 'η'),
    (r'\\zeta', 'ζ'),
    (r'\\xi', 'ξ'),
    (r'\\kappa', 'κ'),
    (r'\\nu', 'ν'),
    (r'\\chi', 'χ'),
    (r'\\psi', 'ψ'),
]

# ---------------------------------------------------------------------------
# Stage 2: Strip remaining LaTeX structure
# ---------------------------------------------------------------------------
STRIP_REPLACE_SPACE: list[str] = [
    r'\\begin\{[^}]*\}.*?\\end\{[^}]*\}',   # Environments (DOTALL) — run first
    r'\$\$.*?\$\$',                           # Display math blocks
    r'\$[^$]*\$',                             # Remaining inline math
    r'\\[a-zA-Z]+',                           # Bare commands
    r'[{}]',                                  # Orphaned braces
]

STRIP_KEEP_ARGUMENT: str = r'\\[a-zA-Z]+\{([^}]*)\}'


def clean_latex(text: str) -> str:
    """Strip LaTeX from abstract text while preserving numeric metrics.
    
    Includes a safety fallback: if the cleaning drops more than 50% of the
    string length, it aborts and returns the whitespace-normalized original 
    text instead to prevent zero-length clean logic failures.
    """
    if not text:
        return ""
        
    original = text
    
    # Stage 1 — preserve readable content
    for pattern, replacement in PRESERVE_PATTERNS:
        text = re.sub(pattern, replacement, text)

    # Stage 2a — strip commands with arguments, keeping the argument text
    text = re.sub(STRIP_KEEP_ARGUMENT, r'\1', text, flags=re.DOTALL)

    # Stage 2b — strip remaining LaTeX structure
    for pattern in STRIP_REPLACE_SPACE:
        text = re.sub(pattern, ' ', text, flags=re.DOTALL)

    # Stage 3 — normalise whitespace
    cleaned = ' '.join(text.split())
    
    # SAFETY FALLBACK: If we accidentally wiped out more than 50% of the text,
    # assume the regex failed catastrophically and revert to original.
    # Only apply to strings longer than 50 characters to avoid false positives on short texts.
    if len(original) > 50 and len(cleaned) < (0.5 * len(original)):
        return ' '.join(original.split())
        
    return cleaned
