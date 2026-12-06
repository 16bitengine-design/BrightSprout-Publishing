import json
from pathlib import Path

import pytest

from brightsprout.generators.puzzle_books import AGE_PROFILES
from brightsprout.idea_engine import (
    IDEA_TEMPLATES,
    IdeaEngineError,
    discover_book_ideas,
    produce_idea_batch,
    validate_book_ideas,
    _create_plan,
)


def test_idea_discovery_is_deterministic_and_ledger_prevents_repeats(tmp_path: Path):
    ledger = tmp_path / "production" / "idea-ledger.json"
    first_path = discover_book_ideas(5, 123, ledger, tmp_path / "first.json")
    second_path = discover_book_ideas(5, 123, ledger, tmp_path / "second.json")
    first = json.loads(first_path.read_text(encoding="utf-8"))
    second = json.loads(second_path.read_text(encoding="utf-8"))
    first_ids = {idea["idea_id"] for idea in first["ideas"]}
    second_ids = {idea["idea_id"] for idea in second["ideas"]}
    assert len(first_ids) == 5
    assert len(second_ids) == 5
    assert first_ids.isdisjoint(second_ids)
    assert len(json.loads(ledger.read_text(encoding="utf-8"))["issued_idea_ids"]) == 10


def test_idea_validation_rejects_duplicate_or_unknown_ids():
    payload = {"schema_version": 1, "ideas": [dict(IDEA_TEMPLATES[0]), dict(IDEA_TEMPLATES[0])]}
    with pytest.raises(IdeaEngineError, match="unique"):
        validate_book_ideas(payload)
    payload = {"schema_version": 1, "ideas": [{"idea_id": "not-a-real-idea"}]}
    with pytest.raises(IdeaEngineError, match="Unknown curated"):
        validate_book_ideas(payload)


def test_idea_batch_generates_review_packages_and_keeps_release_blocked(tmp_path: Path):
    puzzle_idea = next(idea for idea in IDEA_TEMPLATES if idea["generator"] == "puzzle")
    selected = [dict(IDEA_TEMPLATES[0]), dict(puzzle_idea)]
    ideas_path = tmp_path / "ideas.json"
    ideas_path.write_text(
        json.dumps({"schema_version": 1, "seed": 7, "idea_count": 2, "ideas": selected}),
        encoding="utf-8",
    )
    archive = produce_idea_batch(ideas_path, tmp_path / "idea-batch")
    assert archive.is_file()
    index = json.loads((tmp_path / "idea-batch" / "idea-batch.json").read_text(encoding="utf-8"))
    assert index["book_count"] == 2
    assert index["commercially_ready"] is False
    assert {book["category"] for book in index["books"]} == {"picture_book", "puzzle"}
    assert all(book["commercially_ready"] is False for book in index["books"])


def test_curated_puzzle_ideas_only_use_age_appropriate_supported_types():
    puzzle_ideas = [idea for idea in IDEA_TEMPLATES if idea["generator"] == "puzzle"]
    assert puzzle_ideas
    for idea in puzzle_ideas:
        allowed = set(AGE_PROFILES[idea["age_band"]]["puzzles"])
        assert set(idea["puzzle_types"]) <= allowed



def test_curated_colouring_ideas_create_real_colouring_category_plans_without_api_calls(tmp_path: Path):
    from brightsprout.book_types import validate_book_plan

    colouring_ideas = [idea for idea in IDEA_TEMPLATES if idea["generator"] == "colouring_book"]
    assert len(colouring_ideas) >= 2
    for idea in colouring_ideas:
        plan_path = _create_plan(dict(idea), tmp_path / f"{idea['idea_id']}.json")
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        validate_book_plan(plan)
        assert plan["category"] == "colouring"
        assert len(plan["pages"]) == idea["pages"] == 36


def test_math_variation_seed_changes_real_question_content(tmp_path: Path):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == "math_workbook"))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / "math-a.json")
    second = _create_plan({**base, "variation_seed": 5}, tmp_path / "math-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    prompts_a = [q["prompt"] for page in a["pages"] for q in page["questions"]]
    prompts_b = [q["prompt"] for page in b["pages"] for q in page["questions"]]
    assert prompts_a != prompts_b


def test_puzzle_variation_seed_changes_real_puzzle_content(tmp_path: Path):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == "puzzle"))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / "puzzle-a.json")
    second = _create_plan({**base, "variation_seed": 7}, tmp_path / "puzzle-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    puzzles_a = [p for page in a["pages"] for p in page["puzzles"]]
    puzzles_b = [p for page in b["pages"] for p in page["puzzles"]]
    assert puzzles_a != puzzles_b


@pytest.mark.parametrize("generator", ["early_learning", "reference", "stem", "comic", "reading_comprehension", "activity", "poetry", "life_skills"])
def test_specialist_variation_seed_changes_real_page_content(tmp_path: Path, generator: str):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == generator))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / f"{generator}-a.json")
    second = _create_plan({**base, "variation_seed": 19}, tmp_path / f"{generator}-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    content_a = [{k: v for k, v in page.items() if k not in {"page_id", "page_number"}} for page in a["pages"]]
    content_b = [{k: v for k, v in page.items() if k not in {"page_id", "page_number"}} for page in b["pages"]]
    assert content_a != content_b


def test_colouring_variation_seed_changes_real_scene_content(tmp_path: Path):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == "colouring_book"))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / "colour-a.json")
    second = _create_plan({**base, "variation_seed": 11}, tmp_path / "colour-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    scenes_a = [page["scene_description"] for page in a["pages"]]
    scenes_b = [page["scene_description"] for page in b["pages"]]
    assert scenes_a != scenes_b


def test_idea_discovery_assigns_reproducible_variation_seeds(tmp_path: Path):
    first_path = discover_book_ideas(8, 451, tmp_path / "ledger-a.json", tmp_path / "ideas-a.json")
    second_path = discover_book_ideas(8, 451, tmp_path / "ledger-b.json", tmp_path / "ideas-b.json")
    first = json.loads(first_path.read_text(encoding="utf-8"))["ideas"]
    second = json.loads(second_path.read_text(encoding="utf-8"))["ideas"]
    assert [item["variation_seed"] for item in first] == [item["variation_seed"] for item in second]
    assert all(isinstance(item["variation_seed"], int) for item in first)


@pytest.mark.parametrize("generator", ["storybook", "picture_book"])
def test_narrative_variation_seed_changes_coherent_story_content(tmp_path: Path, generator: str):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == generator))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / f"{generator}-a.json")
    second = _create_plan({**base, "variation_seed": 1}, tmp_path / f"{generator}-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    assert len(a["pages"]) == len(b["pages"])
    text_a = " ".join(page["text"] for page in a["pages"])
    text_b = " ".join(page["text"] for page in b["pages"])
    assert text_a != text_b
    assert all(page.get("story_beat") for page in a["pages"])
    assert all(page.get("story_beat") for page in b["pages"])


@pytest.mark.parametrize("generator", ["fairy_tale", "chapter_book"])
def test_long_form_narratives_change_with_variation_seed(tmp_path: Path, generator: str):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == generator))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / f"{generator}-a.json")
    second = _create_plan({**base, "variation_seed": 1}, tmp_path / f"{generator}-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    assert len(a["pages"]) == len(b["pages"])
    text_a = " ".join(page.get("text") or page.get("story_text", "") for page in a["pages"])
    text_b = " ".join(page.get("text") or page.get("story_text", "") for page in b["pages"])
    assert text_a != text_b
    if generator == "fairy_tale":
        assert set(a["story_beats"]) == set(b["story_beats"])


def test_toddler_picture_book_variation_changes_discovery(tmp_path: Path):
    base = dict(next(idea for idea in IDEA_TEMPLATES if idea["generator"] == "picture_book" and idea["age_band"] == "0-2"))
    first = _create_plan({**base, "variation_seed": 0}, tmp_path / "toddler-a.json")
    second = _create_plan({**base, "variation_seed": 1}, tmp_path / "toddler-b.json")
    a = json.loads(first.read_text(encoding="utf-8"))
    b = json.loads(second.read_text(encoding="utf-8"))
    assert [page["text"] for page in a["pages"]] != [page["text"] for page in b["pages"]]


def test_catalogue_replenishment_generates_supported_unique_concepts():
    from brightsprout.idea_engine import replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2027)
    base_ids = {idea["idea_id"] for idea in IDEA_TEMPLATES}
    generated = [idea for idea in catalogue if idea["idea_id"] not in base_ids]
    assert len(generated) >= len(IDEA_TEMPLATES) * 3
    assert len({idea["idea_id"] for idea in catalogue}) == len(catalogue)
    assert all(idea["catalogue_parent_id"] in base_ids for idea in generated)
    assert all(idea["concept"] != next(base["concept"] for base in IDEA_TEMPLATES if base["idea_id"] == idea["catalogue_parent_id"]) for idea in generated)


def test_discovery_replenishes_beyond_original_static_templates(tmp_path: Path):
    ledger = tmp_path / "idea-ledger.json"
    output = tmp_path / "ideas.json"
    payload = {"schema_version": 1, "issued_idea_ids": [idea["idea_id"] for idea in IDEA_TEMPLATES]}
    ledger.write_text(json.dumps(payload), encoding="utf-8")
    path = discover_book_ideas(8, seed=2028, ledger_path=ledger, output_path=output)
    result = json.loads(path.read_text(encoding="utf-8"))
    assert len(result["ideas"]) == 8
    assert all(idea.get("catalogue_parent_id") for idea in result["ideas"])
    assert len({idea["idea_id"] for idea in result["ideas"]}) == 8


@pytest.mark.parametrize("generator", ["fairy_tale", "chapter_book"])
def test_three_long_form_story_archetypes_have_distinct_complete_content(tmp_path: Path, generator: str):
    plans = []
    for seed in range(3):
        idea = dict(next(item for item in IDEA_TEMPLATES if item["generator"] == generator))
        path = _create_plan({**idea, "variation_seed": seed}, tmp_path / f"{generator}-{seed}.json")
        plans.append(json.loads(path.read_text(encoding="utf-8")))
    page_texts = [
        " ".join(page.get("text") or page.get("story_text", "") for page in plan["pages"])
        for plan in plans
    ]
    assert len(set(page_texts)) == 3
    assert all(len(plan["pages"]) >= (36 if generator == "fairy_tale" else 24) for plan in plans)
    if generator == "fairy_tale":
        assert all(set(plan["story_beats"]) == {
            "beginning_and_setting",
            "introduction_of_main_characters",
            "important_events_and_decisions",
            "climax_or_turning_point",
            "resolution_and_ending",
        } for plan in plans)



def test_catalogue_uses_only_generator_compatible_topic_lenses():
    from brightsprout.idea_engine import GENERATOR_LENSES, replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2029)
    generated = [idea for idea in catalogue if idea.get("catalogue_parent_id")]
    for idea in generated:
        assert idea["catalogue_lens"] in {
            lens[0] for lens in GENERATOR_LENSES[idea["generator"]]
        }
        assert idea["catalogue_parent_id"] in {
            base["idea_id"] for base in IDEA_TEMPLATES
            if base["generator"] == idea["generator"]
        }
    assert set(GENERATOR_LENSES) == {idea["generator"] for idea in IDEA_TEMPLATES}


def test_catalogue_replenishment_covers_all_fifteen_publishing_fields():
    from brightsprout.idea_engine import replenish_idea_catalogue

    field_generators = {
        "picture_books": "picture_book",
        "storybooks": "storybook",
        "fairy_tales": "fairy_tale",
        "early_learning": "early_learning",
        "mathematics": "math_workbook",
        "reading": "reading_comprehension",
        "puzzles": "puzzle",
        "activities": "activity",
        "colouring": "colouring_book",
        "chapter_books": "chapter_book",
        "poetry": "poetry",
        "life_skills": "life_skills",
        "knowledge_reference": "reference",
        "stem": "stem",
        "comics": "comic",
    }
    catalogue = replenish_idea_catalogue(2030)
    for field, generator in field_generators.items():
        variants = [
            idea for idea in catalogue
            if idea.get("catalogue_parent_id") and idea["generator"] == generator
        ]
        assert len(variants) >= 3, f"{field} has fewer than three compatible variants"
        assert len({idea["catalogue_lens"] for idea in variants}) >= 3


def test_catalogue_variants_have_distinct_generator_page_content(tmp_path: Path):
    from brightsprout.idea_engine import replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2031)
    for generator in sorted({idea["generator"] for idea in IDEA_TEMPLATES}):
        variants = [
            idea for idea in catalogue
            if idea.get("catalogue_parent_id") and idea["generator"] == generator
        ]
        base = next(idea for idea in IDEA_TEMPLATES if idea["generator"] == generator)
        first = _create_plan(
            {**base, "variation_seed": variants[0]["variation_seed"]},
            tmp_path / f"{generator}-lens-a.json",
        )
        second = _create_plan(
            {**base, "variation_seed": variants[1]["variation_seed"]},
            tmp_path / f"{generator}-lens-b.json",
        )
        a = json.loads(first.read_text(encoding="utf-8"))
        b = json.loads(second.read_text(encoding="utf-8"))
        content_a = [
            {key: value for key, value in page.items() if key not in {"page_id", "page_number"}}
            for page in a["pages"]
        ]
        content_b = [
            {key: value for key, value in page.items() if key not in {"page_id", "page_number"}}
            for page in b["pages"]
        ]
        assert content_a != content_b, f"{generator} variants only differ in metadata"



def test_idea_validation_rejects_lens_from_an_unrelated_generator():
    from brightsprout.idea_engine import replenish_idea_catalogue

    variant = next(
        idea for idea in replenish_idea_catalogue(2032)
        if idea.get("catalogue_parent_id") and idea["generator"] == "math_workbook"
    )
    variant["catalogue_lens"] = "woodland_wisdom"
    with pytest.raises(IdeaEngineError, match="not supported by generator"):
        validate_book_ideas({"schema_version": 1, "ideas": [variant]})


def test_idea_validation_rejects_catalogue_variant_without_variation_seed():
    from brightsprout.idea_engine import replenish_idea_catalogue

    variant = next(
        idea for idea in replenish_idea_catalogue(2033)
        if idea.get("catalogue_parent_id")
    )
    variant.pop("variation_seed")
    with pytest.raises(IdeaEngineError, match="variation seed"):
        validate_book_ideas({"schema_version": 1, "ideas": [variant]})



def test_reference_catalogue_lenses_select_distinct_subject_matter(tmp_path: Path):
    from brightsprout.idea_engine import replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2040)
    variants = {
        idea["catalogue_lens"]: idea
        for idea in catalogue
        if idea.get("catalogue_parent_id") and idea["generator"] == "reference"
    }
    expected = {
        "east_african_wildlife": {"Elephants", "Giraffes", "Zebras", "Lions"},
        "everyday_science": {"Pushes and Pulls", "Light and Shadows", "Magnets", "Food Chains"},
        "farming_reference": {"Preparing Soil", "Choosing Seeds", "Watering Crops", "Crop Rotation"},
    }
    actual = {}
    for lens, idea in variants.items():
        path = _create_plan(idea, tmp_path / f"reference-{lens}.json")
        plan = json.loads(path.read_text(encoding="utf-8"))
        actual[lens] = {page["heading"] for page in plan["pages"]}
        assert len(actual[lens]) == 12
        assert plan["catalogue_provenance"]["lens"] == lens
    for lens, required_topics in expected.items():
        assert required_topics <= actual[lens]
    assert actual["east_african_wildlife"].isdisjoint(actual["everyday_science"])
    assert actual["everyday_science"].isdisjoint(actual["farming_reference"])



def test_stem_catalogue_lenses_select_distinct_safe_activity_content(tmp_path: Path):
    from brightsprout.idea_engine import replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2041)
    variants = {
        idea["catalogue_lens"]: idea
        for idea in catalogue
        if idea.get("catalogue_parent_id") and idea["generator"] == "stem"
    }
    expected = {
        "safe_observations": {"Leaf comparison", "Cloud watching", "Bird observation"},
        "simple_machines": {"Lever model", "Wheel and axle", "Pulley observation"},
        "water_engineering": {"Rainwater route", "Drip irrigation model", "Catchment model"},
    }
    actual = {}
    for lens, idea in variants.items():
        path = _create_plan(idea, tmp_path / f"stem-{lens}.json")
        plan = json.loads(path.read_text(encoding="utf-8"))
        actual[lens] = {page["heading"] for page in plan["pages"]}
        assert len(actual[lens]) == 8
        assert all(page.get("safety") for page in plan["pages"])
        assert plan["safety_policy"]["adult_supervision_required"] is True
    for lens, required_topics in expected.items():
        assert required_topics <= actual[lens]
    assert actual["safe_observations"].isdisjoint(actual["simple_machines"])
    assert actual["simple_machines"].isdisjoint(actual["water_engineering"])



def test_life_skills_catalogue_lenses_generate_distinct_scenario_content(tmp_path: Path):
    from brightsprout.idea_engine import replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2042)
    variants = {
        idea["catalogue_lens"]: idea
        for idea in catalogue
        if idea.get("catalogue_parent_id") and idea["generator"] == "life_skills"
    }
    expected = {
        "safe_choices": {"Crossing Safely", "Online Privacy", "Fire Safety"},
        "money_habits": {"Needs and Wants", "Saving a Goal", "Recognising Scams"},
        "caring_community": {"Welcoming Someone", "Listening Well", "Resolving Disagreement"},
    }
    actual = {}
    for lens, idea in variants.items():
        path = _create_plan(idea, tmp_path / f"life-skills-{lens}.json")
        plan = json.loads(path.read_text(encoding="utf-8"))
        actual[lens] = {page["heading"] for page in plan["pages"]}
        assert len(actual[lens]) == 8
        assert plan["learning_design"]["answer_key_complete"] is True
    for lens, required_topics in expected.items():
        assert required_topics <= actual[lens]
    assert actual["safe_choices"].isdisjoint(actual["money_habits"])
    assert actual["money_habits"].isdisjoint(actual["caring_community"])



def test_reading_catalogue_lenses_generate_distinct_passages_and_grounded_answers(tmp_path: Path):
    from brightsprout.idea_engine import replenish_idea_catalogue

    catalogue = replenish_idea_catalogue(2043)
    variants = {
        idea["catalogue_lens"]: idea
        for idea in catalogue
        if idea.get("catalogue_parent_id") and idea["generator"] == "reading_comprehension"
    }
    expected = {
        "wildlife_reading": {"The Elephant Family", "The Weaver Bird's Nest", "Bees and Flowers"},
        "community_reading": {"A Helpful Market", "The New Pupil", "A Fair Team"},
        "science_reading": {"Why Shadows Change", "A Paper Bridge", "Filtering Demonstration"},
    }
    actual = {}
    for lens, idea in variants.items():
        path = _create_plan(idea, tmp_path / f"reading-{lens}.json")
        plan = json.loads(path.read_text(encoding="utf-8"))
        actual[lens] = {page["heading"] for page in plan["pages"]}
        assert len(actual[lens]) == 8
        assert all(len(page["questions"]) == 3 for page in plan["pages"])
        assert all(
            len(answer_page["answers"]) == 3
            for answer_page in plan["companion_edition"]["pages"]
        )
    for lens, required_topics in expected.items():
        assert required_topics <= actual[lens]
    assert actual["wildlife_reading"].isdisjoint(actual["community_reading"])
    assert actual["community_reading"].isdisjoint(actual["science_reading"])
