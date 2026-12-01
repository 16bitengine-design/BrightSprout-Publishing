import json

import pytest

from brightsprout.story_planner import BEATS, create_story_plan


def test_creates_complete_original_story_plan(tmp_path):
    path = create_story_plan(tmp_path / "river.json")
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert len(plan["pages"]) >= 36
    assert set(plan["story_beats"]) == set(BEATS)
    assert {page["story_beat"] for page in plan["pages"]} == set(BEATS)
    assert all(page["story_text"] and page["scene_description"] for page in plan["pages"])
    assert len({page["page_id"] for page in plan["pages"]}) == len(plan["pages"])
    assert plan["pricing_ugx"]["original"] > 8000
    assert plan["pricing_ugx"]["solution"] > 10000


def test_rejects_short_books_and_unknown_heroes(tmp_path):
    with pytest.raises(ValueError):
        create_story_plan(tmp_path / "short.json", page_count=20)
    with pytest.raises(ValueError):
        create_story_plan(tmp_path / "unknown.json", hero="dragon")


def test_can_expand_story_without_losing_story_beats(tmp_path):
    path = create_story_plan(tmp_path / "long.json", page_count=40)
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert len(plan["pages"]) == 40
    assert set(plan["story_beats"]) == {p["story_beat"] for p in plan["pages"]}
