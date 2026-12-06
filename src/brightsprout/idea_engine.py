"""Curated, deduplicated idea discovery and autonomous draft-book production."""

from __future__ import annotations

import hashlib
import json
import random
import re
import zipfile
from pathlib import Path
from typing import Any

from brightsprout.generators.additional_books import (
    create_activity_book_plan,
    create_beginner_reader_plan,
    create_chapter_book_plan,
    create_fairy_tale_plan,
    create_life_skills_plan,
    create_picture_book_plan,
    create_poetry_book_plan,
    create_reading_comprehension_plan,
)
from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.specialty_books import (
    create_comic_plan,
    create_early_learning_plan,
    create_reference_book_plan,
    create_stem_plan,
)
from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.generators.colouring_books import create_colouring_book_plan
from brightsprout.review_package import build_review_package, validate_review_package


class IdeaEngineError(ValueError):
    """Raised when an idea queue or production batch is invalid."""


def _idea(
    title: str, category: str, generator: str, age_band: str, pages: int,
    concept: str, learning_objective: str, **extra: Any,
) -> dict[str, Any]:
    idea_id = re.sub(r"[^a-z0-9]+", "-", f"{category}-{title}".lower()).strip("-")
    return {
        "idea_id": idea_id,
        "title": title,
        "category": category,
        "generator": generator,
        "age_band": age_band,
        "pages": pages,
        "concept": concept,
        "learning_objective": learning_objective,
        **extra,
    }


IDEA_TEMPLATES: tuple[dict[str, Any], ...] = (
    _idea("A Garden of Tiny Sounds", "picture_book", "picture_book", "0-2", 12,
          "A toddler notices gentle sounds in a garden with a trusted friend.",
          "Build shared-reading vocabulary around familiar nature sounds.",
          hero="Mina", friend="Toto", setting="a sunny garden"),
    _idea("The Little Seed's Big Day", "picture_book", "picture_book", "3-5", 12,
          "Two friends follow a seed through the first stages of growth.",
          "Introduce simple plant growth and caring for living things.",
          hero="Mina", friend="Toto", setting="a school garden"),
    _idea("The Lantern at the River Bend", "storybook", "storybook", "6-8", 18,
          "Two children follow a mysterious lantern and learn to work together.",
          "Develop cooperation, observation and problem-solving.",
          hero="Ayo", friend="Kito", setting="a riverside village"),
    _idea("The Day the Wind Went Quiet", "storybook", "storybook", "11-13", 18,
          "A group of friends investigate an unusual change in their valley.",
          "Explore resilience, evidence gathering and community responsibility.",
          hero="Nia", friend="Sam", setting="a mountain valley"),
    _idea("The Tortoise and the Rain Drum", "fairy_tale_folktale", "fairy_tale", "5-7", 36,
          "A patient tortoise helps a woodland community prepare for dry weather.",
          "Explore patience, planning and sharing resources.",
          hero="turtle", setting="East African woodland"),
    _idea("The Lion Who Learned to Listen", "fairy_tale_folktale", "fairy_tale", "7-9", 36,
          "A proud lion discovers that the smallest voices can solve a great problem.",
          "Explore humility, listening and collective wisdom.",
          hero="lion", setting="African savannah"),
    _idea("Letters Around the Market", "early_learning", "early_learning", "3-5", 8,
          "Young learners recognise letters and beginning sounds through market objects.",
          "Practise letter recognition and initial sounds."),
    _idea("Counting in the Garden", "early_learning", "early_learning", "6-8", 8,
          "Children count, sort and compare familiar garden objects.",
          "Strengthen counting, sorting and simple patterns."),
    _idea("Maths at the Market", "educational", "math_workbook", "6-8", 8,
          "Everyday market situations introduce addition and subtraction.",
          "Practise age-appropriate arithmetic in familiar contexts.",
          subject="mathematics", operations=["addition", "subtraction"]),
    _idea("Market Maths: Multiply, Share and Save", "educational", "math_workbook", "9-10", 8,
          "Children use familiar market stalls, fruit baskets and savings jars to practise multiplication and division.",
          "Connect equal groups, sharing and everyday financial numeracy.",
          subject="mathematics", operations=["multiplication", "division"]),
    _idea("Read, Think and Discover", "educational", "reading_comprehension", "9-10", 8,
          "Short original passages build inference and evidence-based answers.",
          "Strengthen reading comprehension and vocabulary.",
          subject="literacy"),
    _idea("Patterns and Pathways", "puzzle", "puzzle", "6-8", 12,
          "A progressive set of number sequences, odd-one-out questions and simple arithmetic challenges.",
          "Develop number reasoning, classification and step-by-step problem-solving.",
          puzzle_types=["number_sequence", "odd_one_out", "simple_math"]),
    _idea("Logic at the Lake", "puzzle", "puzzle", "9-10", 12,
          "A themed collection of deduction, sequence and word puzzles.",
          "Develop logical reasoning and careful reading.",
          puzzle_types=["number_sequence", "simple_math", "word_order"]),
    _idea("Think, Match and Sequence", "activity", "activity", "6-8", 12,
          "Varied selection activities build observation and ordering skills.",
          "Practise matching, sequencing and classification."),
    _idea("Animal Adventures: Activity Book", "activity", "activity", "9-10", 12,
          "Animal-themed activities combine classification, clues and patterns.",
          "Build observation, categorisation and reasoning."),
    _idea("Mina and the Blue Umbrella", "beginner_reader", "beginner_reader", "3-5", 8,
          "A short, controlled-vocabulary story follows Mina on a rainy day.",
          "Build confidence with short sentences and picture cues."),
    _idea("Kito's New Neighbour", "beginner_reader", "beginner_reader", "6-8", 8,
          "Kito meets a new neighbour and learns how to make a friend.",
          "Practise fluent reading and social vocabulary."),
    _idea("The Map of Whispering Hill", "chapter_book", "chapter_book", "9-10", 24,
          "A group of friends solve clues left on an old hillside map.",
          "Develop persistence, inference and teamwork."),
    _idea("The Hidden Library of Jinja", "chapter_book", "chapter_book", "11-13", 24,
          "Young explorers uncover a forgotten library and its community history.",
          "Explore research, local history and responsible curiosity."),
    _idea("Little Poems for Rainy Days", "poetry_rhymes", "poetry", "6-8", 12,
          "Short original poems explore rain, friendship and the natural world.",
          "Encourage rhythm, expressive reading and vocabulary."),
    _idea("Rhymes from the River", "poetry_rhymes", "poetry", "9-10", 12,
          "A collection of poems uses river imagery to explore change and belonging.",
          "Develop imagery, rhythm and interpretation."),
    _idea("Kind Choices, Safe Choices", "life_skills", "life_skills", "6-8", 8,
          "Everyday scenarios help children practise kindness and personal safety.",
          "Recognise safe choices and respectful behaviour."),
    _idea("Smart Money Habits for Kids", "life_skills", "life_skills", "9-10", 8,
          "Simple scenarios introduce needs, wants, saving and thoughtful spending.",
          "Build foundational financial literacy."),
    _idea("Amazing Animals of East Africa", "knowledge_reference", "reference", "6-8", 12,
          "Illustrated topic cards introduce familiar East African wildlife.",
          "Build factual knowledge and curiosity about wildlife."),
    _idea("How Our World Works", "knowledge_reference", "reference", "9-10", 12,
          "Short reference entries explain everyday science and geography.",
          "Build research habits and scientific vocabulary."),
    _idea("Safe Science at Home", "stem_exploration", "stem", "6-8", 8,
          "Adult-supervised, low-risk observations explore everyday science.",
          "Practise observation, prediction and safe investigation."),
    _idea("Build, Test and Discover", "stem_exploration", "stem", "9-10", 8,
          "Guided design challenges introduce testing and improving simple models.",
          "Develop engineering design and evidence-based reflection."),
    _idea("Maya and Kito: The Garden Mystery", "comic", "comic", "6-8", 8,
          "Two friends investigate why plants in one garden bed are not growing.",
          "Practise observation, sequencing and collaborative problem-solving."),
    _idea("The Lost Compass", "comic", "comic", "9-10", 8,
          "A lost compass leads a team through a sequence of clues and decisions.",
          "Develop inference, map awareness and teamwork."),
    _idea("The Cloud That Carried a Message", "picture_book", "picture_book", "6-8", 12,
          "A child follows a cloud's changing shapes and learns to tell a story.",
          "Develop imagination and descriptive language.",
          hero="Ayo", friend="Nia", setting="a green hillside"),
    _idea("The River's Secret Song", "storybook", "storybook", "9-10", 18,
          "Friends investigate a change in a local stream and learn about stewardship.",
          "Explore environmental care and evidence gathering.",
          hero="Ayo", friend="Nia", setting="a riverside community"),
    _idea("The Weaver Bird's Promise", "fairy_tale_folktale", "fairy_tale", "9-12", 36,
          "A weaver bird keeps a promise that brings a divided community together.",
          "Explore honesty, responsibility and reconciliation.",
          hero="bird", setting="East African woodland"),
    _idea("Young Inventors' Question Book", "stem_exploration", "stem", "11-13", 8,
          "Safe, adult-supervised investigations begin with questions and evidence.",
          "Develop scientific inquiry and critical thinking."),
    _idea("Colourful Creatures: Forest Friends", "colouring", "colouring_book", "5-7", 36,
          "A guided colouring adventure introduces forest animals, habitats and caring for nature.",
          "Build observation, fine-motor control and early nature vocabulary.",
          hero="elephant", setting="East African woodland"),
    _idea("Little Garden Explorers: A Colouring Journey", "colouring", "colouring_book", "5-7", 36,
          "Children explore seeds, flowers, garden tools and helpful insects through a themed colouring journey.",
          "Recognise plant parts, garden life and responsible care for living things.",
          hero="rabbit", setting="a lively school garden"),
)



# A lens is offered only to generators whose page structure and learning goals can
# support it. This prevents, for example, attaching a road-safety theme to a folktale
# or a gardening setting to a maths workbook without changing the actual book.
GENERATOR_LENSES: dict[str, tuple[tuple[str, str, str, str], ...]] = {
    "picture_book": (
        ("garden_discovery", "Garden Discoveries", "a child-friendly garden", "noticing living things and caring for plants"),
        ("rainy_day", "Rainy Day Wonders", "a cosy home and rainy garden", "weather words, observation and sensory language"),
        ("market_sounds", "Market Sounds", "a friendly neighbourhood market", "familiar sounds, objects and descriptive vocabulary"),
    ),
    "storybook": (
        ("river_stewardship", "River Keepers", "a riverside community", "care for shared water and evidence-based problem-solving"),
        ("neighbourhood_helpers", "Neighbourhood Helpers", "a busy neighbourhood", "cooperation and helping others"),
        ("weather_mystery", "The Weather Mystery", "a changing valley", "observation, resilience and careful investigation"),
    ),
    "fairy_tale": (
        ("woodland_wisdom", "Woodland Wisdom", "an East African woodland", "patience, shared resources and collective wisdom"),
        ("river_community", "The River Community", "a village beside a river", "cooperation and caring for the natural world"),
        ("savannah_promise", "Savannah Promises", "the African savannah", "honesty, responsibility and reconciliation"),
    ),
    "early_learning": (
        ("market_letters", "Market Letters", "familiar market objects", "letter recognition and beginning sounds"),
        ("garden_counting", "Garden Counting", "a school garden", "counting, sorting and simple patterns"),
        ("home_shapes", "Shapes at Home", "a familiar home", "recognising shapes, colours and everyday objects"),
    ),
    "math_workbook": (
        ("market_number", "Market Number Skills", "a community market", "addition, subtraction and everyday numeracy"),
        ("garden_measure", "Garden Maths", "a school garden", "counting, grouping and simple measurement"),
        ("sharing_fairly", "Sharing Fairly", "a family and community setting", "equal groups, division and fair sharing"),
    ),
    "reading_comprehension": (
        ("wildlife_reading", "Wildlife Reading", "East African habitats", "finding evidence and learning wildlife vocabulary"),
        ("community_reading", "Community Stories", "a local community", "inference, sequence and understanding others"),
        ("science_reading", "Everyday Science Reading", "familiar science settings", "explaining ideas using evidence from a passage"),
    ),
    "puzzle": (
        ("number_logic", "Number Logic", "number patterns and quantities", "number reasoning and step-by-step problem-solving"),
        ("word_detectives", "Word Detectives", "letters, words and clues", "vocabulary, classification and careful reading"),
        ("shape_sequences", "Shape Sequences", "shapes and visual patterns", "visual reasoning and pattern recognition"),
    ),
    "activity": (
        ("nature_observation", "Nature Observers", "plants and animals nearby", "observation, matching and classification"),
        ("journey_activities", "Journey Activities", "familiar neighbourhood routes", "sequencing, direction and safe movement"),
        ("maker_activities", "Young Maker Activities", "a simple making project", "planning, ordering and problem-solving"),
    ),
    "beginner_reader": (
        ("home_reading", "Home Reading", "a familiar home", "controlled vocabulary about everyday routines"),
        ("friendship_reading", "Friendship Readers", "a school and neighbourhood", "simple dialogue and social vocabulary"),
        ("nature_reading", "Nature Readers", "a garden and nearby natural spaces", "short sentences about familiar nature"),
    ),
    "chapter_book": (
        ("community_mystery", "Community Mystery", "a lively community", "inference, teamwork and responsible curiosity"),
        ("heritage_discovery", "Heritage Discovery", "a place rich in local history", "research, memory and respect for heritage"),
        ("young_inventors", "Young Inventors", "a community workshop", "planning, testing and evidence-based decisions"),
    ),
    "poetry": (
        ("rain_poems", "Rain Poems", "rainy days and changing skies", "rhythm, sound and descriptive language"),
        ("river_poems", "River Poems", "rivers and the natural world", "imagery, observation and expressive reading"),
        ("friendship_poems", "Friendship Poems", "friendship and community", "emotion words, rhythm and belonging"),
    ),
    "life_skills": (
        ("safe_choices", "Safe Choices", "home, school and neighbourhood situations", "personal safety and respectful behaviour"),
        ("money_habits", "Smart Money Habits", "everyday family and market choices", "needs, wants, saving and thoughtful spending"),
        ("caring_community", "Caring Communities", "shared community spaces", "kindness, communication and responsibility"),
    ),
    "reference": (
        ("east_african_wildlife", "East African Wildlife", "East African habitats", "factual knowledge about animals and habitats"),
        ("everyday_science", "Everyday Science", "familiar everyday environments", "scientific vocabulary and evidence-based explanation"),
        ("farming_reference", "Farming and Growing", "small farms and gardens", "food growing, plant care and sustainable practices"),
    ),
    "stem": (
        ("safe_observations", "Safe Science Observations", "adult-supervised everyday settings", "observation, prediction and safe investigation"),
        ("simple_machines", "Simple Machines", "a supervised maker space", "design, testing and improving simple models"),
        ("water_engineering", "Water Wise Engineering", "a community water setting", "problem-solving around water conservation"),
    ),
    "comic": (
        ("garden_mystery", "Garden Mystery", "a school garden", "observation, sequencing and collaborative problem-solving"),
        ("market_adventure", "Market Adventure", "a lively community market", "inference, communication and everyday numeracy"),
        ("clean_neighbourhood", "Clean Neighbourhood", "a shared neighbourhood", "teamwork and responsible waste handling"),
    ),
    "colouring_book": (
        ("woodland_animals", "Woodland Animals", "an East African woodland", "animal recognition and habitat vocabulary"),
        ("garden_life", "Garden Life", "a lively school garden", "plant parts, garden life and care for living things"),
        ("farm_friends", "Farm Friends", "a small family farm", "familiar farm animals, crops and responsible care"),
    ),
}


def replenish_idea_catalogue(seed: int = 2026) -> list[dict[str, Any]]:
    """Expand each curated seed only through generator-compatible topic lenses.

    Variation seeds alter the generator's actual page content. Lens metadata and
    titles are restricted to topics the relevant generator can represent honestly.
    """
    expanded: list[dict[str, Any]] = [dict(item) for item in IDEA_TEMPLATES]
    for base in IDEA_TEMPLATES:
        lenses = GENERATOR_LENSES.get(base["generator"], ())
        for wave_index, (lens_id, label, setting, focus) in enumerate(lenses):
            variant = dict(base)
            variant["title"] = f"{base['title']}: {label}"
            variant["idea_id"] = re.sub(
                r"[^a-z0-9]+", "-", f"{base['idea_id']}-{lens_id}"
            ).strip("-")
            variant["catalogue_parent_id"] = base["idea_id"]
            variant["catalogue_lens"] = lens_id
            variant["catalogue_wave"] = wave_index + 1
            variant["concept"] = (
                f"{base['concept']} This edition specifically explores {focus} through {setting}."
            )
            variant["learning_objective"] = (
                f"{base['learning_objective']} Learners also practise {focus}."
            )
            # Only generators with a real setting input receive the new setting.
            if base["generator"] in {"picture_book", "storybook", "fairy_tale", "colouring_book"}:
                variant["setting"] = setting
            # Variation is deterministic and changes generator-level page content.
            digest = hashlib.sha256(
                f"{seed}:{base['idea_id']}:{lens_id}".encode("utf-8")
            ).hexdigest()
            variant["variation_seed"] = int(digest[:8], 16)
            expanded.append(variant)
    return expanded


def validate_book_ideas(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("schema_version") != 1 or not isinstance(payload.get("ideas"), list):
        raise IdeaEngineError("Unsupported or incomplete book-ideas file")
    ideas = payload["ideas"]
    ids = [idea.get("idea_id") for idea in ideas if isinstance(idea, dict)]
    if len(ids) != len(ideas) or len(ids) != len(set(ids)) or any(not value for value in ids):
        raise IdeaEngineError("Every idea must have a unique, non-empty idea_id")
    parents = {item["idea_id"]: item for item in IDEA_TEMPLATES}
    for idea in ideas:
        parent_id = idea.get("catalogue_parent_id", idea["idea_id"])
        parent = parents.get(parent_id)
        if parent is None:
            raise IdeaEngineError(f"Unknown curated idea parent: {parent_id}")
        if idea.get("category") != parent["category"] or idea.get("generator") != parent["generator"]:
            raise IdeaEngineError(f"Category or generator mismatch for idea: {idea['idea_id']}")
        if not str(idea.get("concept", "")).strip() or not str(idea.get("learning_objective", "")).strip():
            raise IdeaEngineError(f"Idea lacks a substantive concept or learning objective: {idea['idea_id']}")
        if idea.get("catalogue_parent_id"):
            supported_lenses = {lens[0] for lens in GENERATOR_LENSES.get(parent["generator"], ())}
            if idea.get("catalogue_lens") not in supported_lenses:
                raise IdeaEngineError(f"Topic lens is not supported by generator for idea: {idea['idea_id']}")
            if not isinstance(idea.get("variation_seed"), int) or isinstance(idea.get("variation_seed"), bool):
                raise IdeaEngineError(f"Catalogue variant lacks a reproducible variation seed: {idea['idea_id']}")
    return ideas


def discover_book_ideas(
    count: int = 16,
    seed: int = 2026,
    ledger_path: str | Path = "production/idea-ledger.json",
    output_path: str | Path = "build/book-ideas.json",
) -> Path:
    """Select fresh, curated ideas and record them so future runs do not repeat them."""
    if not isinstance(count, int) or isinstance(count, bool) or count < 1:
        raise IdeaEngineError("count must be a positive integer")
    ledger_file = Path(ledger_path)
    if ledger_file.exists():
        try:
            ledger = json.loads(ledger_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise IdeaEngineError(f"Could not read idea ledger: {exc}") from exc
    else:
        ledger = {"schema_version": 1, "issued_idea_ids": []}
    if ledger.get("schema_version") != 1 or not isinstance(ledger.get("issued_idea_ids"), list):
        raise IdeaEngineError("Unsupported idea ledger")
    issued = set(ledger["issued_idea_ids"])
    available = [
        item for item in replenish_idea_catalogue(seed)
        if item["idea_id"] not in issued
    ]
    random.Random(seed).shuffle(available)
    if count > len(available):
        raise IdeaEngineError(
            f"Requested {count} ideas, but only {len(available)} unused ideas remain in the replenished catalogue"
        )
    selected = available[:count]
    for item in selected:
        if "variation_seed" not in item:
            digest = hashlib.sha256((str(seed) + ":" + item["idea_id"]).encode("utf-8")).hexdigest()
            item["variation_seed"] = int(digest[:8], 16)
    ledger["issued_idea_ids"].extend(item["idea_id"] for item in selected)
    ledger["issued_idea_ids"] = list(dict.fromkeys(ledger["issued_idea_ids"]))
    ledger_file.parent.mkdir(parents=True, exist_ok=True)
    ledger_file.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "seed": seed, "idea_count": len(selected), "ideas": selected}
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def _create_plan_unannotated(idea: dict[str, Any], path: Path) -> Path:
    generator = idea["generator"]
    title, age_band, pages = idea["title"], idea["age_band"], idea["pages"]
    if generator == "colouring_book":
        return create_colouring_book_plan(
            path, title, idea.get("hero", "elephant"),
            idea.get("setting", "a friendly woodland"), age_band, pages, idea.get("variation_seed", 0),
        )
    if generator == "picture_book":
        return create_picture_book_plan(
            path, title, idea.get("hero", "Mina"), idea.get("friend", "Toto"),
            idea.get("setting", "a sunny garden"), age_band, pages,
            idea.get("variation_seed", 0),
        )
    if generator == "storybook":
        return create_storybook_plan(
            path, title, idea.get("hero", "Mina"), idea.get("friend", "Toto"),
            idea.get("setting", "a village"), age_band, pages,
            variation_seed=idea.get("variation_seed", 0),
        )
    if generator == "fairy_tale":
        return create_fairy_tale_plan(
            path, title, idea.get("hero", "turtle"), idea.get("setting", "African woodland"),
            age_band, pages, idea.get("variation_seed", 0),
        )
    if generator == "early_learning":
        return create_early_learning_plan(path, title, age_band, pages, idea.get("variation_seed", 0))
    if generator == "math_workbook":
        return create_math_workbook_plan(path, title, age_band, pages, idea.get("operations"), idea.get("variation_seed", 0))
    if generator == "reading_comprehension":
        return create_reading_comprehension_plan(path, title, age_band, pages, idea.get("variation_seed", 0), idea.get("catalogue_lens"))
    if generator == "puzzle":
        return create_puzzle_book_plan(path, title, age_band, pages, idea.get("puzzle_types"), idea.get("variation_seed", 0))
    if generator == "activity":
        return create_activity_book_plan(path, title, age_band, pages, idea.get("variation_seed", 0))
    if generator == "beginner_reader":
        return create_beginner_reader_plan(path, title, age_band, pages, idea.get("variation_seed", 0))
    if generator == "chapter_book":
        return create_chapter_book_plan(path, title, age_band, pages, idea.get("variation_seed", 0))
    if generator == "poetry":
        return create_poetry_book_plan(path, title, age_band, pages, idea.get("variation_seed", 0))
    if generator == "life_skills":
        return create_life_skills_plan(path, title, age_band, pages, idea.get("variation_seed", 0), idea.get("catalogue_lens"))
    if generator == "reference":
        return create_reference_book_plan(path, title, age_band, pages, idea.get("variation_seed", 0), idea.get("catalogue_lens"))
    if generator == "stem":
        return create_stem_plan(path, title, age_band, pages, idea.get("variation_seed", 0), idea.get("catalogue_lens"))
    if generator == "comic":
        return create_comic_plan(path, title, age_band, pages, idea.get("variation_seed", 0), idea.get("catalogue_lens"))
    raise IdeaEngineError(f"Unsupported generator: {generator}")



def _create_plan(idea: dict[str, Any], path: Path) -> Path:
    """Create a generator plan and persist the idea's educational provenance."""
    target = _create_plan_unannotated(idea, path)
    plan = json.loads(target.read_text(encoding="utf-8"))
    plan["concept"] = idea.get("concept", "")
    plan["learning_objective"] = idea.get("learning_objective", "")
    if idea.get("catalogue_parent_id"):
        plan["catalogue_provenance"] = {
            "parent_idea_id": idea["catalogue_parent_id"],
            "lens": idea.get("catalogue_lens"),
            "wave": idea.get("catalogue_wave"),
        }
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def produce_idea_batch(ideas_path: str | Path, output_dir: str | Path) -> Path:
    """Turn a discovered idea queue into validated review packages and one batch archive."""
    try:
        payload = json.loads(Path(ideas_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IdeaEngineError(f"Could not read idea queue: {exc}") from exc
    ideas = validate_book_ideas(payload)
    destination = Path(output_dir).resolve()
    plans_dir = destination / "plans"
    packages_dir = destination / "review-packages"
    plans_dir.mkdir(parents=True, exist_ok=True)
    packages_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    for idea in ideas:
        plan_path = _create_plan(idea, plans_dir / f"{idea['idea_id']}.json")
        # AI storybook artwork is an explicit production stage; never substitute
        # the rejected geometric renderer when creating an idea review package.
        package_dir = packages_dir / idea["idea_id"]
        build_review_package(plan_path, package_dir)
        validation = validate_review_package(package_dir)
        manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        records.append({
            "idea_id": idea["idea_id"],
            "book_id": plan["book_id"],
            "title": plan["title"],
            "category": plan["category"],
            "age_range": plan["age_range"],
            "page_count": len(plan["pages"]),
            "plan_path": plan_path.relative_to(destination).as_posix(),
            "package_path": package_dir.relative_to(destination).as_posix(),
            "files_checked": validation["files_checked"],
            "release_gates": manifest["release_gates"],
            "commercially_ready": False,
        })
    index = {
        "schema_version": 1,
        "idea_count": len(records),
        "book_count": len(records),
        "commercially_ready": False,
        "books": records,
    }
    index_path = destination / "idea-batch.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    archive_path = destination.with_suffix(".zip")
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(destination.rglob("*")):
            if path.is_file() and path != archive_path:
                archive.write(path, path.relative_to(destination))
    return archive_path
