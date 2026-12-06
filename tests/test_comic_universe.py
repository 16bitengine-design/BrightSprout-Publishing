import json

import pytest

from brightsprout.generators.specialty_books import (
    BRIGHTPATH_HEROES,
    BRIGHTPATH_STORY_ARCS,
    create_comic_plan,
)


def test_brightpath_crew_has_four_distinct_original_hero_profiles():
    names = [hero["name"] for hero in BRIGHTPATH_HEROES]
    aliases = [hero["hero_name"] for hero in BRIGHTPATH_HEROES]
    assert len(names) == len(set(names)) == 4
    assert len(aliases) == len(set(aliases)) == 4
    assert all(hero["hero_skill"] and hero["signature_tool"] for hero in BRIGHTPATH_HEROES)
    assert all(hero["limitation"] for hero in BRIGHTPATH_HEROES)
    assert all(hero["visual_identity"] for hero in BRIGHTPATH_HEROES)


@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_brightpath_comics_have_coherent_eight_page_arcs_and_locked_heroes(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"{arc}.json",
        title=f"The Brightpath Crew: {arc.replace('_', ' ').title()}",
        age_band="6-8",
        pages=8,
        variation_seed=17,
        topic_lens=arc,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["series"]["team_name"] == "The Brightpath Crew"
    assert plan["story_arc"] == arc
    assert len(plan["pages"]) == 8
    assert len(plan["characters"]) == 4
    assert {character["name"] for character in plan["characters"]} == {
        "Amani", "Nia", "Kito", "Zuri"
    }
    assert all(len(page["panels"]) == 3 for page in plan["pages"])
    assert all(page["learning_takeaway"] for page in plan["pages"])
    assert all(
        panel.get("visual") and panel.get("dialogue") and panel.get("acting")
        for page in plan["pages"] for panel in page["panels"]
    )
    assert plan["content_status"] == "original_hero_comic_script_artwork_and_visual_review_required"


def test_brightpath_story_arcs_are_distinct_and_not_randomly_reordered():
    headings = {
        arc: [scene[0] for scene in scenes]
        for arc, scenes in BRIGHTPATH_STORY_ARCS.items()
    }
    assert all(len(items) == 8 for items in headings.values())
    assert len({tuple(items) for items in headings.values()}) == 3
    assert headings["garden_mystery"][0] == "The Wilted Row"
    assert headings["garden_mystery"][-1] == "The Brightpath Promise"
    assert headings["market_adventure"][0] == "The Missing Stall Signs"
    assert headings["clean_neighbourhood"][0] == "The Blocked Footpath"


def test_comic_generator_rejects_unknown_story_arcs(tmp_path):
    with pytest.raises(ValueError, match="Unsupported comic story lens"):
        create_comic_plan(tmp_path / "invalid.json", topic_lens="borrowed_superhero_world")
