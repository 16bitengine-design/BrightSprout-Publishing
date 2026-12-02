from __future__ import annotations

import pytest

from brightsprout.book_types import BookPlanError, BOOK_PROFILES, validate_book_plan


def make_plan(category: str, pages: int | None = None):
    count = pages or BOOK_PROFILES[category]["min_pages"]
    return {
        "schema_version": 1,
        "book_id": "test-book",
        "title": "A Bright Beginning",
        "category": category,
        "age_range": {"min_age": 6, "max_age": 8},
        "pages": [{"page_id": f"p{i}", "page_type": "activity", "instruction": "Circle the correct answer."} for i in range(count)],
        "trim_size": "A5",
    }


@pytest.mark.parametrize("category", list(BOOK_PROFILES))
def test_all_registered_book_categories_accept_age_appropriate_plan(category):
    plan = make_plan(category)
    if category == "puzzle":
        plan["companion_edition"] = {"type": "answer_key"}
    validate_book_plan(plan)


def test_puzzle_requires_an_answer_key_companion():
    plan = make_plan("puzzle")
    with pytest.raises(BookPlanError, match="require a companion_edition"):
        validate_book_plan(plan)


@pytest.mark.parametrize("instruction", [
    "Draw a picture of your favourite animal.",
    "Sketch your own bridge.",
    "Make your own picture of the forest.",
    "Create your own drawing of Nala.",
])
def test_activity_books_reject_free_drawing_tasks(instruction):
    plan = make_plan("activity")
    plan["pages"][0]["instruction"] = instruction
    with pytest.raises(BookPlanError, match="free-drawing instructions"):
        validate_book_plan(plan)


def test_colouring_supplied_picture_is_not_a_free_drawing_task():
    plan = make_plan("colouring")
    plan["pages"][0]["instruction"] = "Colour the picture of Nala and her friends."
    validate_book_plan(plan)


def test_storybook_can_include_narrative_text_without_activity_restriction():
    plan = make_plan("storybook")
    plan["pages"][0]["page_type"] = "story"
    plan["pages"][0]["page_text"] = "Nala found a path beside the river."
    validate_book_plan(plan)


@pytest.mark.parametrize("age_range", [
    {"min_age": -1, "max_age": 4},
    {"min_age": 5, "max_age": 14},
    {"min_age": 9, "max_age": 8},
])
def test_age_range_must_stay_within_zero_to_thirteen(age_range):
    plan = make_plan("storybook")
    plan["age_range"] = age_range
    with pytest.raises(BookPlanError, match="within ages 0–13"):
        validate_book_plan(plan)
