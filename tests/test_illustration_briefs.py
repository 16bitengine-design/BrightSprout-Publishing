import json
import pytest
from brightsprout.illustration_briefs import create_illustration_briefs
from brightsprout.production import ProductionError, REQUIRED_STORY_BEATS


def make_plan(path, story=False):
    beats = sorted(REQUIRED_STORY_BEATS)
    pages = []
    for i in range(36):
        pages.append({
            "page_id": f"page-{i+1}",
            "scene_description": f"A child discovers a new part of the enchanted forest, scene {i+1}.",
            "story_beat": beats[i % len(beats)] if story else None,
        })
    data = {
        "schema_version": 1, "book_id": "forest-tale", "title": "The Enchanted Forest",
        "book_type": "fairy_tale_or_folktale" if story else "standard_coloring_or_activity",
        "story_beats": beats if story else [], "pages": pages,
    }
    path.write_text(json.dumps(data), encoding="utf-8")


def test_creates_paired_prompt_briefs(tmp_path):
    source, target = tmp_path / "plan.json", tmp_path / "briefs.json"
    make_plan(source, story=True)
    create_illustration_briefs(source, target)
    result = json.loads(target.read_text(encoding="utf-8"))
    assert result["page_count"] == 36
    assert result["artwork_status"] == "briefs_only_not_rendered"
    assert "black-and-white coloring-book line art" in result["pages"][0]["original_art_prompt"]
    assert "full-colour reference" in result["pages"][0]["solution_art_prompt"]


def test_rejects_storyboard_without_all_story_beats(tmp_path):
    source, target = tmp_path / "plan.json", tmp_path / "briefs.json"
    make_plan(source, story=True)
    data = json.loads(source.read_text(encoding="utf-8"))
    for page in data["pages"]:
        page["story_beat"] = "beginning_and_setting"
    source.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProductionError, match="illustrate every required story beat"):
        create_illustration_briefs(source, target)
