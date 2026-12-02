import pytest

from brightsprout.book_types import BOOK_PROFILES, BookPlanError, validate_book_plan


def plan(category="picture_book", min_age=3, max_age=5, count=8):
    return {
        "schema_version": 1,
        "book_id": "sample-title",
        "title": "A Small Woodland Adventure",
        "category": category,
        "age_range": {"min_age": min_age, "max_age": max_age},
        "trim_size": "A5",
        "pages": [{"page_id": f"page-{n+1}", "content": "Sample page"} for n in range(count)],
    }


def test_catalogue_covers_multiple_book_families():
    assert len(BOOK_PROFILES) >= 12
    assert "colouring" in BOOK_PROFILES
    assert "chapter_book" in BOOK_PROFILES
    assert "stem_exploration" in BOOK_PROFILES


def test_picture_book_does_not_inherit_36_page_colouring_rule():
    validate_book_plan(plan("picture_book", count=8))


def test_chapter_book_uses_its_own_minimum():
    with pytest.raises(BookPlanError, match="at least 24 pages"):
        validate_book_plan(plan("chapter_book", count=12))


@pytest.mark.parametrize("minimum,maximum", [(-1, 3), (2, 14), (5, 4), (0, 14)])
def test_age_range_must_stay_within_zero_to_thirteen(minimum, maximum):
    with pytest.raises(BookPlanError, match="ages 0–13"):
        validate_book_plan(plan(min_age=minimum, max_age=maximum))


def test_duplicate_page_ids_are_rejected():
    data = plan()
    data["pages"][1]["page_id"] = data["pages"][0]["page_id"]
    with pytest.raises(BookPlanError, match="unique"):
        validate_book_plan(data)


def test_puzzle_book_requires_answer_key_metadata_only_when_supplied():
    data = plan("puzzle", count=12)
    data["companion_edition"] = {"type": "answer_key", "required": True}
    validate_book_plan(data)


def test_colouring_books_keep_their_own_profile():
    assert BOOK_PROFILES["colouring"]["illustration"] == "essential"
    assert BOOK_PROFILES["colouring"]["min_pages"] == 12
