"""Content-level rules shared by the general-purpose children's book pipeline.

These checks are deliberately narrow and transparent: they catch explicit free-drawing
tasks in activity-style books without pretending to assess literary or pedagogical quality.
"""
from __future__ import annotations

import re
from typing import Any

_ACTIVITY_CATEGORIES = {"activity", "puzzle", "colouring"}
_ACTIVITY_PAGE_TYPES = {"activity", "puzzle", "game", "worksheet"}
_TEXT_FIELDS = (
    "instruction", "activity_prompt", "task", "prompt", "page_text",
    "body", "question", "description",
)
_FREE_DRAWING_PATTERNS = (
    re.compile(r"\\b(?:draw|sketch|illustrate)\\b", re.IGNORECASE),
    re.compile(r"\\bmake\\s+(?:your|their|a)\\s+(?:own\\s+)?(?:picture|drawing|illustration)\\b", re.IGNORECASE),
    re.compile(r"\\bcreate\\s+(?:your|their)\\s+(?:own\\s+)?(?:picture|drawing|illustration)\\b", re.IGNORECASE),
)


class ContentValidationError(ValueError):
    """Raised when a book plan violates a content production rule."""


def validate_activity_instructions(plan: dict[str, Any]) -> None:
    """Reject free-drawing tasks in activity-oriented book plans.

    Colouring supplied illustrations remains allowed. Children may colour, circle,
    tick, count, match, trace a maze, find words and answer questions; they are not
    instructed to invent or draw pictures.
    """
    category = plan.get("category")
    for page in plan.get("pages", []):
        if not isinstance(page, dict):
            continue
        page_type = str(page.get("page_type", page.get("content_type", ""))).lower()
        is_activity = category in _ACTIVITY_CATEGORIES or page_type in _ACTIVITY_PAGE_TYPES
        if not is_activity:
            continue
        for field in _TEXT_FIELDS:
            value = page.get(field)
            if not isinstance(value, str):
                continue
            if any(pattern.search(value) for pattern in _FREE_DRAWING_PATTERNS):
                page_id = page.get("page_id", "unknown")
                raise ContentValidationError(
                    f"Page {page_id}: free-drawing instructions are not allowed; "
                    "use colouring, circling, ticking, matching, counting or solvable puzzles instead."
                )
