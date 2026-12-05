import json

from brightsprout.book_types import validate_book_plan
from brightsprout.generators.colouring_books import SCENES, create_colouring_book_plan


def test_creates_valid_36_page_colouring_plan_with_distinct_illustration_briefs(tmp_path):
    path = create_colouring_book_plan(
        tmp_path / "colouring.json",
        title="Colourful Creatures: Forest Friends",
        hero="elephant",
        setting="East African woodland",
        age_band="5-7",
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    validate_book_plan(plan)

    assert plan["category"] == "colouring"
    assert plan["trim_size"] == "A5"
    assert len(plan["pages"]) == 36
    assert len({page["page_id"] for page in plan["pages"]}) == 36
    assert len({page["scene_description"] for page in plan["pages"]}) == 36
    assert all(page["scene_description"] and page["illustration_brief"] for page in plan["pages"])
    assert all(page["activity_instruction"].startswith("Colour") for page in plan["pages"])
    assert plan["companion_edition"]["type"] == "colour_reference"
    assert plan["production_notes"]["artwork_status"] == "not_generated"


def test_rejects_short_or_oversized_colouring_plans(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="36–40"):
        create_colouring_book_plan(tmp_path / "short.json", page_count=35)
    with pytest.raises(ValueError, match="36–40"):
        create_colouring_book_plan(tmp_path / "long.json", page_count=41)


def test_scene_library_has_at_least_36_distinct_editorial_concepts():
    assert len(SCENES) >= 36
    assert len({name for name, _ in SCENES}) == len(SCENES)
