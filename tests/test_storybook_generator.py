from __future__ import annotations

import json

import pytest

from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.procedural_art import infer_page_characters


def test_storybook_generator_creates_valid_plan_with_complete_arc(tmp_path):
    target = create_storybook_plan(
        tmp_path / "story.json", "The Feather Trail", "Amara", "Kito",
        "a green woodland", "6-8", 18,
    )
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert plan["category"] == "storybook"
    assert plan["age_range"] == {"min_age": 6, "max_age": 8}
    assert len(plan["pages"]) == 18
    assert {page["story_beat"] for page in plan["pages"]} == {
        "opening", "character", "rising_action", "turning_point", "resolution", "ending"
    }
    assert len({page["page_id"] for page in plan["pages"]}) == 18
    assert all(page["scene_description"] for page in plan["pages"])


@pytest.mark.parametrize("age_band", ["0-2", "3-5", "6-8", "9-10", "11-13"])
def test_storybook_generator_supports_all_age_bands(tmp_path, age_band):
    target = create_storybook_plan(tmp_path / "book.json", "A New Day", "Mina", "Toto", "the garden", age_band)
    assert json.loads(target.read_text())["age_range"]["min_age"] >= 0


def test_storybook_generator_rejects_invalid_page_count(tmp_path):
    with pytest.raises(ValueError, match="at least 8"):
        create_storybook_plan(tmp_path / "bad.json", "Short", "Mina", "Toto", "the garden", page_count=7)


def test_storybook_plan_preserves_structured_character_designs(tmp_path):
    characters = [
        {"name": "Mina", "species": "rabbit", "role": "protagonist", "personality": "curious"},
        {"name": "Toto", "species": "tortoise", "role": "friend", "personality": "thoughtful"},
    ]
    target = create_storybook_plan(
        tmp_path / "cast.json", "River Friends", "Mina", "Toto", "a river valley",
        characters=characters,
    )
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert plan["characters"] == characters



def test_default_storybook_cast_uses_distinct_child_characters(tmp_path):
    target = create_storybook_plan(
        tmp_path / "children.json", "Mina and Toto", "Mina", "Toto", "a garden"
    )
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert [character["species"] for character in plan["characters"][:2]] == ["child_a", "child_b"]
    page = plan["pages"][2]
    cast = infer_page_characters(plan, page["text"] + " " + page["scene_description"])
    assert cast == ["child_a", "child_b"]



def test_toddler_storybook_uses_short_shared_reading_phrases_and_large_type(tmp_path):
    from brightsprout.design_system import resolve_design

    target = create_storybook_plan(
        tmp_path / "first-words.json", "My First Little Nature Book",
        "Mina", "Toto", "a sunny garden", age_band="0-2",
    )
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert plan["age_range"] == {"min_age": 0, "max_age": 2}
    assert len(plan["pages"]) == 12
    assert plan["reader_support"]["one_short_phrase_per_page"] is True
    assert plan["reader_support"]["high_contrast_illustration_recommended"] is True
    assert max(len(page["text"].split()) for page in plan["pages"]) <= 4
    assert resolve_design(plan)["type"]["body"] == 17
