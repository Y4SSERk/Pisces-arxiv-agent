"""Path utilities for safe resolution of resource paths across the project."""

from pathlib import Path

def get_project_root() -> Path:
    """Get the absolute path to the project root directory.

    Resolves relative to the location of this file.
    """
    return Path(__file__).resolve().parents[1]


def read_prompt(filename: str) -> str:
    """Read the content of a prompt file from the prompts directory.

    Args:
        filename: Name of the prompt file (e.g. 'synthesis.txt').

    Returns:
        Content of the prompt file as a string.
    """
    prompt_path = get_project_root() / "prompts" / filename
    return prompt_path.read_text(encoding="utf-8")
