"""Flexible planning profiles for children's books across ages 0–13.

This module deliberately separates book planning from the legacy paired
colouring/activity production pipeline. Not every title needs 36 pages,
colouring artwork, or a solution edition.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from brightsprout.content_validation import ContentValidationError, validate_activity_instructions

AGE_MIN = 0
AGE_MAX = 13

BOOK_PROFILES: dict[str, dict[str, Any]] = {
    "picture_book": {"label": "Picture book", "min_pages": 8, "illustration": "essential", "companion": "optional"},
    "storybook": {"label": "Storybook", "min_pages": 8, "illustration": "recommended", "companion": "optional"},
    "fairy_tale_folktale": {"label": "Fairy tale or folktale", "min_pages": 12, "illustration": "recommended", "companion": "optional"},
    "early_learning": {"label": "Early-learning book", "min_pages": 8, "illustration": "recommended", "companion": "optional"},
    "educational": {"label": "Educational book", "min_pages": 8, "illustration": "as_needed", "companion": "optional"},
    "activity": {"label": "Activity book", "min_pages": 12, "illustration": "as_needed", "companion": "answers_recommended"},
    "colouring": {"label": "Colouring book", "min_pages": 12, "illustration": "essential", "companion": "colour_reference_optional"},
    "puzzle": {"label": "Puzzle and brain-games book", "min_pages": 12, "illustration": "as_needed", "companion": "answer_key_required"},
    "beginner_reader": {"label": "Beginner reader", "min_pages": 8, "illustration": "recommended", "companion": "optional"},
    "chapter_book": {"label": "Chapter book", "min_pages": 24, "illustration": "optional", "companion": "optional"},
    "comic": {"label": "Comic or graphic story", "min_pages": 8, "illustration": "essential", "companion": "optional"},
    "poetry_rhymes": {"label": "Poetry and rhymes", "min_pages": 8, "illustration": "recommended", "companion": "optional"},
    "knowledge_reference": {"label": "Knowledge and reference", "min_pages": 12, "illustration": "as_needed", "companion": "optional"},
    "stem_exploration": {"label": "STEM and experiments", "min_pages": 8, "illustration": "as_needed", "companion": "solutions_or_safety_notes"},
    "life_skills": {"label": "Life skills and wellbeing", "min_pages": 8, "illustration": "recommended", "companion": "optional"},
}

AGE_BANDS = [
    {"label": "Babies and toddlers", "min_age": 0, "max_age": 2},
    {"label": "Preschool", "min_age": 3, "max_age": 5},
    {"label": "Early primary", "min_age": 6, "max_age": 8},
    {"label": "Middle primary", "min_age": 9, "max_age": 10},
    {"label": "Older children", "min_age": 11, "max_age": 13},
]


class BookPlanError(ValueError):
    """Raised when a general-purpose children's book plan is invalid."""


def _question_ids(pages: list[dict[str, Any]]) -> list[str]:
    """Collect stable IDs for questions and puzzles in the reader-facing edition."""
    identifiers: list[str] = []
    for page in pages:
        if page.get("question_id"):
            identifiers.append(str(page["question_id"]))
        for collection in ("questions", "puzzles"):
            for item in page.get(collection, []):
                identifier = item.get("question_id") or item.get("puzzle_id")
                if identifier:
                    identifiers.append(str(identifier))
    return identifiers


def _answer_ids(pages: list[dict[str, Any]]) -> list[str]:
    """Collect stable IDs from companion answer pages."""
    identifiers: list[str] = []
    for page in pages:
        for answer in page.get("answers", []):
            identifier = answer.get("question_id") or answer.get("puzzle_id")
            if identifier:
                identifiers.append(str(identifier))
    return identifiers


def validate_book_plan(data: dict[str, Any]) -> None:
    """Validate shared metadata without imposing one genre's page rules on all books."""
    if data.get("schema_version") != 1:
        raise BookPlanError("schema_version must be 1")
    for field in ("book_id", "title"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise BookPlanError(f"{field} is required")

    category = data.get("category")
    if category not in BOOK_PROFILES:
        raise BookPlanError(f"Unsupported category: {category!r}")

    age = data.get("age_range")
    if not isinstance(age, dict):
        raise BookPlanError("age_range must contain min_age and max_age")
    minimum, maximum = age.get("min_age"), age.get("max_age")
    if (not isinstance(minimum, int) or isinstance(minimum, bool)
            or not isinstance(maximum, int) or isinstance(maximum, bool)
            or minimum < AGE_MIN or maximum > AGE_MAX or minimum > maximum):
        raise BookPlanError("age_range must be a valid range within ages 0–13")

    pages = data.get("pages")
    if not isinstance(pages, list) or not pages:
        raise BookPlanError("At least one planned page is required")
    page_ids = [page.get("page_id") for page in pages if isinstance(page, dict)]
    if len(page_ids) != len(pages) or any(not isinstance(pid, str) or not pid.strip() for pid in page_ids):
        raise BookPlanError("Every page must be an object with a non-empty page_id")
    if len(page_ids) != len(set(page_ids)):
        raise BookPlanError("page_id values must be unique")

    if any(Path(pid).name != pid or "/" in pid or "\\" in pid or pid in {".", ".."} for pid in page_ids):
        raise BookPlanError("page_id values must be safe filename components")

    for page in pages:
        materials = page.get("support_materials", [])
        if not isinstance(materials, list):
            raise BookPlanError("support_materials must be a list when supplied")
        for material in materials:
            if isinstance(material, str):
                if not material.strip():
                    raise BookPlanError("support material names cannot be empty")
            elif isinstance(material, dict):
                if not isinstance(material.get("name"), str) or not material["name"].strip():
                    raise BookPlanError("support material objects require a non-empty name")
            else:
                raise BookPlanError("support materials must be names or objects with a name")
        for asset_key in ("illustration_path", "artwork_path"):
            asset_value = page.get(asset_key)
            if asset_value:
                if not isinstance(asset_value, str):
                    raise BookPlanError(f"{asset_key} must be a relative file path")
                asset_path = Path(asset_value)
                if asset_path.is_absolute() or ".." in asset_path.parts or "\\" in asset_value:
                    raise BookPlanError(f"{asset_key} must stay inside the book plan directory")

    minimum_pages = BOOK_PROFILES[category]["min_pages"]
    requested_minimum = data.get("minimum_pages", minimum_pages)
    if not isinstance(requested_minimum, int) or isinstance(requested_minimum, bool) or requested_minimum < 1:
        raise BookPlanError("minimum_pages must be a positive integer")
    required = max(minimum_pages, requested_minimum)
    if len(pages) < required:
        raise BookPlanError(
            f"{category} plans need at least {required} pages under the selected profile; "
            f"found {len(pages)}"
        )

    companion = data.get("companion_edition")
    if companion is not None and not isinstance(companion, dict):
        raise BookPlanError("companion_edition must be an object when supplied")
    if category == "puzzle":
        if not isinstance(companion, dict) or companion.get("type") not in {"answer_key", "solutions"}:
            raise BookPlanError("Puzzle books require a companion_edition of type answer_key or solutions")

    if isinstance(companion, dict) and companion.get("type") in {"answer_key", "solutions"}:
        # Metadata-only companion declarations remain valid while a book is being
        # planned. Once companion pages are supplied, enforce complete page pairing
        # and exact question-to-answer coverage.
        companion_pages = companion.get("pages")
        if companion_pages is not None:
            if not isinstance(companion_pages, list) or len(companion_pages) != len(pages):
                raise BookPlanError("Answer-key/solution editions must have one companion page per reader page")
            companion_page_ids = [page.get("page_id") for page in companion_pages if isinstance(page, dict)]
            if len(companion_page_ids) != len(companion_pages) or any(
                not isinstance(page_id, str) or not page_id.strip() for page_id in companion_page_ids
            ):
                raise BookPlanError("Every companion page needs a non-empty page_id")
            if len(companion_page_ids) != len(set(companion_page_ids)):
                raise BookPlanError("Companion page_id values must be unique")
            expected_answers = _question_ids(pages)
            supplied_answers = _answer_ids(companion_pages)
            if expected_answers:
                if len(supplied_answers) != len(set(supplied_answers)):
                    raise BookPlanError("Companion answer IDs must be unique")
                if set(expected_answers) != set(supplied_answers):
                    missing = sorted(set(expected_answers) - set(supplied_answers))
                    extra = sorted(set(supplied_answers) - set(expected_answers))
                    details = []
                    if missing:
                        details.append("missing: " + ", ".join(missing[:5]))
                    if extra:
                        details.append("unexpected: " + ", ".join(extra[:5]))
                    raise BookPlanError("Companion answer key does not match reader questions (" + "; ".join(details) + ")")

    trim = data.get("trim_size", "A5")
    if trim not in {"A4", "A5", "A6", "US_LETTER", "CUSTOM"}:
        raise BookPlanError("trim_size must be A4, A5, A6, US_LETTER or CUSTOM")
    if trim == "CUSTOM" and not isinstance(data.get("custom_trim_mm"), dict):
        raise BookPlanError("CUSTOM trim_size requires custom_trim_mm")

    try:
        validate_activity_instructions(data)
    except ContentValidationError as exc:
        raise BookPlanError(str(exc)) from exc


def load_and_validate_book_plan(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BookPlanError(f"Could not read book plan: {exc}") from exc
    if not isinstance(data, dict):
        raise BookPlanError("Book plan root must be a JSON object")
    validate_book_plan(data)
    return data
