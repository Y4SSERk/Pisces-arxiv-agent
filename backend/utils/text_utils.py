"""General text normalisation helpers for the Pisces pipeline.

These functions handle HTML entity decoding, whitespace collapse, and
author name formatting — operations that sit between raw XML parsing
and Pydantic validation.
"""

import html
import re
from datetime import date


def strip_html_entities(text: str) -> str:
    """Decode HTML entities and remove any residual XML artifacts.

    Args:
        text: String potentially containing ``&amp;``, ``&lt;``, etc.

    Returns:
        String with HTML entities resolved to their Unicode equivalents.
    """
    text = html.unescape(text)
    # Remove any residual XML tags (e.g. stray <p> or <br/>)
    text = re.sub(r'<[^>]+>', ' ', text)
    return text


def normalise_whitespace(text: str) -> str:
    """Collapse all runs of whitespace into single spaces and strip edges.

    Args:
        text: Input text with potentially excessive whitespace.

    Returns:
        Trimmed text with single-space separation.
    """
    return ' '.join(text.split())


def format_author_name(full_name: str) -> str:
    """Convert a full author name to ``Last, F.`` format.

    Handles common academic name formats. Falls back to the original
    string if parsing fails.

    Args:
        full_name: Author name, e.g. ``"John A. Smith"`` or ``"Smith, John"``.

    Returns:
        Formatted name like ``"Smith, J."`` or the original on failure.
    """
    full_name = full_name.strip()
    if not full_name:
        return full_name

    # Already in "Last, First" format
    if ',' in full_name:
        parts = full_name.split(',', 1)
        last = parts[0].strip()
        first = parts[1].strip()
        if first:
            return f"{last}, {first[0]}."
        return last

    # "First [Middle] Last" format
    parts = full_name.split()
    if len(parts) == 1:
        return parts[0]

    last = parts[-1]
    first_initial = parts[0][0]
    return f"{last}, {first_initial}."


def parse_arxiv_date(date_str: str) -> date:
    """Parse an ArXiv date string to a ``datetime.date``.

    ArXiv returns dates in ISO 8601 format with optional time component:
    ``2024-01-15T12:00:00Z`` or ``2024-01-15``.

    Args:
        date_str: Date string from the ArXiv API response.

    Returns:
        Parsed ``date`` object.

    Raises:
        ValueError: If the date string cannot be parsed.
    """
    # Strip time component if present
    date_part = date_str.split('T')[0]
    return date.fromisoformat(date_part)
