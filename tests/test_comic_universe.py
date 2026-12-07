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

@pytest.mark.parametrize("seed, expected_arc", [
    (0, "garden_mystery"),
    (1, "market_adventure"),
    (2, "clean_neighbourhood"),
])
def test_default_comic_route_uses_brightpath_heroes_and_complete_panels(
    tmp_path, seed, expected_arc
):
    path = create_comic_plan(
        tmp_path / f"default-{seed}.json",
        variation_seed=seed,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["story_arc"] == expected_arc
    assert len(plan["pages"]) == 8
    assert all(len(page["panels"]) == 3 for page in plan["pages"])
    assert all(
        panel.get("acting") and panel.get("dialogue") and panel.get("visual")
        for page in plan["pages"] for panel in page["panels"]
    )
    serialized = json.dumps(plan)
    assert "Maya" not in serialized
    assert "Kito" in serialized
    assert "Brightpath Crew" in serialized

@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_each_comic_third_panel_advances_the_story_with_distinct_action(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"story-beats-{arc}.json",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    third_panels = [page["panels"][2] for page in plan["pages"]]
    dialogue = [panel["dialogue"] for panel in third_panels]
    visuals = [panel["visual"] for panel in third_panels]
    hero_names = {hero["name"] for hero in BRIGHTPATH_HEROES}

    assert len(set(dialogue)) == 8
    assert len(set(visuals)) == 8
    assert all(panel["character"] in hero_names for panel in third_panels)
    assert all("One step at a time. Together." not in line for line in dialogue)
    assert all(len(panel["acting"].split()) >= 8 for panel in third_panels)



@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_every_panel_has_scene_specific_acting_and_a_clear_three_step_beat(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"panel-sequence-{arc}.json",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    expected_roles = [
        "scene_setup_or_discovery",
        "evidence_or_decision",
        "consequence_or_next_step",
    ]
    all_dialogue = []
    for page in plan["pages"]:
        panels = page["panels"]
        assert [panel["narrative_role"] for panel in panels] == expected_roles
        assert len({panel["dialogue"].strip() for panel in panels}) == 3
        for panel in panels[:2]:
            assert panel["character"] in {"Amani", "Nia", "Kito", "Zuri", "All four"}
            assert panel["visual"] in panel["acting"]
            assert len(panel["acting"].split()) >= 12
        all_dialogue.extend(panel["dialogue"].strip() for panel in panels)
    assert len(all_dialogue) == len(set(all_dialogue)), "A story should not recycle speech across panels"



@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_every_hero_has_a_named_contribution_in_each_panel_position(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"hero-roles-{arc}.json",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    hero_names = {hero["name"] for hero in BRIGHTPATH_HEROES}

    for panel_position in range(3):
        named_contributors = {
            page["panels"][panel_position]["character"]
            for page in plan["pages"]
            if page["panels"][panel_position]["character"] in hero_names
        }
        assert named_contributors == hero_names, (
            f"{arc}: every hero must contribute by name in panel position "
            f"{panel_position + 1}"
        )

@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_named_hero_contributions_are_balanced_across_the_full_arc(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"balanced-heroes-{arc}.json",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    hero_names = {hero["name"] for hero in BRIGHTPATH_HEROES}
    counts = {name: 0 for name in hero_names}

    for page in plan["pages"]:
        for panel in page["panels"]:
            character = panel["character"]
            if character in hero_names:
                counts[character] += 1

    assert min(counts.values()) >= 5, (
        f"{arc}: every hero should make at least five individually credited "
        f"panel contributions across the eight-page arc; got {counts}"
    )
    assert max(counts.values()) - min(counts.values()) <= 2, (
        f"{arc}: named panel contributions should remain reasonably balanced; "
        f"got {counts}"
    )

@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_each_comic_page_causes_or_prepares_the_next_scene(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"continuity-{arc}.json",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    pages = plan["pages"]

    assert pages[0]["continuity_from_previous"] == "Opening scene establishes the problem."
    for current_page, next_page in zip(pages, pages[1:]):
        bridge = current_page["sets_up_next"]
        assert bridge == next_page["continuity_from_previous"]
        assert len(bridge.split()) >= 12
        assert bridge.endswith(".")

    assert pages[-1]["sets_up_next"] == "The resolved story is shared with the community."
    bridges = [page["sets_up_next"] for page in pages[:-1]]
    assert len(bridges) == len(set(bridges)), "Each page transition must have its own causal bridge"


@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_brightpath_heroes_keep_distinct_voice_directions_in_every_speaking_panel(
    tmp_path, arc
):
    path = create_comic_plan(
        tmp_path / f"voices-{arc}.json",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    profiles = {hero["name"]: hero for hero in plan["hero_profiles"]}

    assert set(profiles) == {"Amani", "Nia", "Kito", "Zuri"}
    assert len({profile["voice"] for profile in profiles.values()}) == 4
    assert all(profile["speech_habit"] for profile in profiles.values())

    for page in plan["pages"]:
        for panel in page["panels"]:
            speaker = panel["character"]
            if speaker in profiles:
                assert panel["voice_direction"] == profiles[speaker]["voice"]
            else:
                assert speaker == "All four"
                assert "shared team line" in panel["voice_direction"]

@pytest.mark.parametrize("arc", ["garden_mystery", "market_adventure", "clean_neighbourhood"])
def test_brightpath_speech_balloons_stay_brief_for_ages_six_to_eight(tmp_path, arc):
    path = create_comic_plan(
        tmp_path / f"brief-dialogue-{arc}.json",
        age_band="6-8",
        topic_lens=arc,
        pages=8,
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    for page in plan["pages"]:
        for panel in page["panels"]:
            word_count = len(panel["dialogue"].split())
            assert word_count <= 14, (
                f"{arc}, {page['page_id']}, panel {panel['panel_number']}: "
                f"speech balloon has {word_count} words"
            )

