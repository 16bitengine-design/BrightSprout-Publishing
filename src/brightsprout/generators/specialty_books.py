"""Specialist first-draft generators for early learning, reference, STEM and comics.

These templates create structured, reviewable content. Factual, safety and
literary review remain required before publication. No activity asks children
to create freehand drawings.
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

AGE_BANDS = {
    "3-5": (3, 5),
    "6-8": (6, 8),
    "9-10": (9, 10),
    "11-13": (11, 13),
}


def _varied(items: list[Any], variation_seed: int) -> list[Any]:
    """Return a deterministic permutation so each seed changes real page content."""
    if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
        raise ValueError("variation_seed must be an integer")
    return random.Random(variation_seed).sample(items, k=len(items))


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "brightsprout-book"


def _save(output: str | Path, plan: dict[str, Any]) -> Path:
    from brightsprout.book_types import validate_book_plan
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def _base(title: str, category: str, age_band: str, pages: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    if age_band not in AGE_BANDS:
        raise ValueError(f"age_band must be one of: {', '.join(AGE_BANDS)}")
    low, high = AGE_BANDS[age_band]
    return {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title.strip(),
        "category": category,
        "age_range": {"min_age": low, "max_age": high},
        "trim_size": "A5",
        "pages": pages,
        "companion_edition": None,
        "production_status": "draft_requires_subject_editorial_and_layout_review",
    }


def create_early_learning_plan(
    output: str | Path, title: str = "Little Learners: Letters and Numbers",
    age_band: str = "3-5", pages: int = 8,
    variation_seed: int = 0,
) -> Path:
    """Create age-banded early-learning pages using selection and matching, never free drawing."""
    if age_band not in {"3-5", "6-8"}:
        raise ValueError("early-learning generator supports age bands 3-5 and 6-8")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("early-learning books require at least 8 pages")
    activities = [
        ("Letters", "Circle the letter A.", ["A", "B", "C"], "A"),
        ("Beginning sounds", "Which word begins with the /b/ sound?", ["sun", "ball", "fish"], "ball"),
        ("Counting", "Count the stars and choose the correct number.", ["3", "4", "5"], "4"),
        ("Shapes", "Choose the shape with three sides.", ["circle", "triangle", "square"], "triangle"),
        ("Colours", "Which item is usually green?", ["leaf", "cloud", "banana"], "leaf"),
        ("Sorting", "Choose the animal from this group.", ["chair", "goat", "spoon"], "goat"),
        ("Patterns", "What comes next: red, blue, red, blue, ...?", ["red", "green", "yellow"], "red"),
        ("Everyday words", "Which word names something used when it rains?", ["umbrella", "pillow", "plate"], "umbrella"),
    ]
    activities = _varied(activities, variation_seed)
    if pages > len(activities):
        raise ValueError(f"early-learning draft currently supports at most {len(activities)} distinct activities")
    pages_data = []
    answers = []
    for index in range(pages):
        heading, instruction, options, answer = activities[index % len(activities)]
        qid = f"learn-{index + 1:03d}"
        pages_data.append({
            "page_id": f"page-{index + 1:03d}", "heading": heading,
            "instruction": instruction, "activity_type": "circle_one",
            "question_id": qid, "options": options,
            "child_action": "circle_or_select_one_answer",
        })
        answers.append({"question_id": qid, "answer": answer})
    plan = _base(title, "early_learning", age_band, pages_data)
    plan["companion_edition"] = {
        "type": "solutions", "title": f"{title} — Grown-up Answer Guide",
        "pages": [{"page_id": f"answer-{i+1:03d}", "answers": [answer]}
                  for i, answer in enumerate(answers)],
    }
    plan["learning_design"] = {
        "skills": ["letter recognition", "early vocabulary", "counting", "classification", "patterns"],
        "interaction_policy": "circle_select_match_or_say; no free-drawing tasks",
        "answer_key_complete": True,
    }
    return _save(output, plan)


REFERENCE_ENTRIES = [
    ("The Sun", "The Sun is a star at the centre of our solar system.", "It gives Earth light and warmth.", "Never look directly at the Sun."),
    ("Earth", "Earth is the planet where we live.", "Most of Earth's surface is covered by water.", "Use a globe or picture to explore continents and oceans."),
    ("The Moon", "The Moon is Earth's natural satellite.", "It appears to change shape during the month because we see different portions lit by the Sun.", "Observe the Moon with an adult; never look at the Sun."),
    ("Water", "Water can be found as a liquid, solid ice or water vapour.", "Heating and cooling can change water from one state to another.", "Do not taste unknown liquids."),
    ("Plants", "Most plants need light, water, air and suitable nutrients to grow.", "Roots take in water and help anchor a plant.", "Wash hands after handling soil or plants."),
    ("Habitats", "A habitat is a place where an organism lives.", "Different organisms need different food, water, shelter and conditions.", "Observe wild animals from a safe distance."),
    ("Weather", "Weather describes conditions such as temperature, wind, rain and cloud cover.", "Weather can change from day to day.", "Go indoors during lightning and severe storms."),
    ("Healthy habits", "Sleep, movement, clean water and varied foods support wellbeing.", "Handwashing with soap helps reduce the spread of germs.", "Ask a trusted adult when you feel unwell."),
    ("Sound", "Sound is made by vibrations that travel through a material.", "Our ears detect sound vibrations.", "Keep loud sounds away from your ears."),
    ("Materials", "Materials have properties such as hardness, flexibility and absorbency.", "Different materials are useful for different purposes.", "Ask an adult before testing unfamiliar materials."),
    ("The water cycle", "Water moves through evaporation, condensation and precipitation.", "The Sun provides energy that helps water evaporate.", "Never drink untreated water."),
    ("Living things", "Living things grow, use energy and respond to their surroundings.", "Animals and plants have different needs and life processes.", "Treat living things gently."),
]

REFERENCE_TOPIC_BANKS = {
    "east_african_wildlife": [
        ("Elephants", "Elephants are large mammals that live in parts of Africa and Asia.", "They use their trunks to smell, drink, grasp and communicate.", "Observe elephants only in safe, responsible wildlife settings."),
        ("Giraffes", "Giraffes are tall mammals with long necks and patterned coats.", "Their height helps them reach leaves high in trees.", "Wild giraffes should be watched from a safe distance."),
        ("Zebras", "Zebras are African equids with distinctive black-and-white stripes.", "Each zebra has a unique stripe pattern.", "Never approach or feed wild animals."),
        ("Lions", "Lions are social cats that live in groups called prides.", "Lions are predators and play a role in food webs.", "Learn about lions through books or guided wildlife visits."),
        ("Hippos", "Hippos are large mammals that spend much time in water.", "They come onto land to graze and can be dangerous.", "Stay far from riverbanks where hippos may be present."),
        ("Flamingos", "Flamingos are long-legged birds that often feed in shallow water.", "Their food can contribute to the pink colour of their feathers.", "Watch water birds quietly without disturbing them."),
        ("Chameleons", "Chameleons are reptiles with independently moving eyes.", "Many chameleons can change colour for communication and temperature control.", "Do not handle wild reptiles."),
        ("Weaver Birds", "Many weaver birds build woven nests from plant fibres.", "Nest building can be part of courtship and breeding behaviour.", "Observe nests without touching or disturbing them."),
        ("African Penguins", "African penguins are seabirds that live along the southern African coast.", "They are adapted for swimming and catching fish.", "Protect coastal habitats and never disturb nesting birds."),
        ("Termites", "Termites are insects that live in organised colonies.", "Some termites help break down dead plant material and improve soil processes.", "Observe termite mounds without damaging them."),
        ("Frogs", "Frogs are amphibians; many begin life as tadpoles in water.", "Their life cycle links aquatic and land environments.", "Look without collecting wild frogs or tadpoles."),
        ("Pollinators", "Bees and other animals can move pollen between flowers.", "Pollination helps many plants produce seeds and fruit.", "Watch insects calmly and do not disturb nests."),
    ],
    "everyday_science": [
        ("Pushes and Pulls", "A force is a push or a pull that can change an object's motion.", "Forces can make objects start moving, stop or change direction.", "Use safe, light objects and keep pathways clear."),
        ("Light and Shadows", "Light travels from sources such as the Sun and lamps.", "An object can make a shadow when it blocks light.", "Never look directly at the Sun or into bright lamps."),
        ("Sound", "Sound is produced by vibrations.", "Vibrations travel through materials and can reach our ears.", "Keep sounds at a comfortable volume."),
        ("Magnets", "Magnets attract some materials, including iron.", "Not every metal is attracted to an ordinary magnet.", "Use large, child-safe magnets with adult guidance."),
        ("States of Water", "Water can exist as ice, liquid water and water vapour.", "Heating and cooling can change water between these states.", "Never taste unknown liquids or handle hot water."),
        ("Plant Needs", "Plants need light, water, air and suitable nutrients to grow.", "Different plants need different growing conditions.", "Wash hands after gardening."),
        ("Day and Night", "Earth rotates, giving places alternating periods of daylight and darkness.", "The Sun appears to move across the sky because Earth rotates.", "Never look directly at the Sun."),
        ("Materials", "Materials have properties such as flexibility, hardness and absorbency.", "These properties help people choose materials for different uses.", "Test only clean, familiar materials with adult guidance."),
        ("The Water Cycle", "Water moves through evaporation, condensation and precipitation.", "The water cycle continually moves water through the environment.", "Never drink untreated water."),
        ("Soil", "Soil contains mineral particles, organic matter, air and water.", "Healthy soil supports plant roots and many living organisms.", "Wash hands after touching soil."),
        ("Simple Machines", "Levers, wheels and pulleys can make some tasks easier.", "Simple machines change how a force is applied.", "Use only stable, age-appropriate demonstration models."),
        ("Food Chains", "A food chain shows how energy passes between living things.", "Plants often form the starting point of land food chains.", "Observe wildlife without disturbing it."),
    ],
    "farming_reference": [
        ("Preparing Soil", "Soil provides support, water and nutrients for many crops.", "Adding suitable organic matter can improve some soils.", "Use clean tools and wash hands after handling soil."),
        ("Choosing Seeds", "Different crops grow best under different conditions.", "Seed choice should match local climate, soil and available water.", "Ask a knowledgeable adult before planting unfamiliar seeds."),
        ("Watering Crops", "Plants need water, but too much water can harm roots.", "Watering needs depend on the crop, soil and weather.", "Use clean water and avoid slippery work areas."),
        ("Compost", "Compost is made as suitable organic materials break down.", "Finished compost can add organic matter to soil.", "Do not handle waste or compost without adult guidance."),
        ("Mulching", "Mulch is a layer of material placed on the soil surface.", "Suitable mulch can help reduce water loss and limit some weeds.", "Use clean plant material and avoid sharp or mouldy waste."),
        ("Crop Rotation", "Crop rotation means growing different crop groups in sequence.", "Rotation can help manage some pests and maintain soil health.", "Choose crops suited to the local growing season."),
        ("Pollination on Farms", "Some crops depend on insects or other animals to move pollen.", "Pollination can support fruit and seed production.", "Do not disturb or handle pollinator nests."),
        ("Weed Management", "Weeds are plants growing where they are not wanted.", "Managing weeds can reduce competition for water, light and nutrients.", "Never use chemicals without trained adult supervision."),
        ("Harvesting Carefully", "Crops are harvested when they reach a suitable stage.", "Careful harvesting helps protect food quality and reduce waste.", "Use safe tools only with adult supervision."),
        ("Storing Harvests", "Dry, clean and suitable storage helps protect many harvested foods.", "Different crops need different storage conditions.", "Never eat food that is mouldy or spoiled."),
        ("Farm Records", "Farmers can keep records of planting, weather and harvests.", "Records help compare results and plan future work.", "Keep records with dates and clear units."),
        ("Protecting Water", "Clean water is important for people, animals and crops.", "Careful water use helps farms and communities.", "Do not drink water unless it is known to be safe."),
    ],
}



def create_reference_book_plan(
    output: str | Path, title: str = "Discover Our World",
    age_band: str = "6-8", pages: int = 12,
    variation_seed: int = 0,
    topic_lens: str | None = None,
) -> Path:
    """Create a topic-card reference book from a curated, review-required fact bank."""
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 12:
        raise ValueError("knowledge/reference books require at least 12 pages")
    if topic_lens is not None:
        if topic_lens not in REFERENCE_TOPIC_BANKS:
            raise ValueError(f"Unsupported reference topic lens: {topic_lens}")
        source_entries = REFERENCE_TOPIC_BANKS[topic_lens]
    else:
        source_entries = REFERENCE_ENTRIES
    if pages > len(source_entries):
        raise ValueError(f"reference draft currently supports at most {len(source_entries)} distinct topics for this lens")
    entries = _varied(source_entries, variation_seed)
    pages_data = []
    for index in range(pages):
        topic, fact, detail, prompt = entries[index % len(entries)]
        pages_data.append({
            "page_id": f"page-{index + 1:03d}", "heading": topic,
            "fact": fact, "why_it_matters": detail, "explore": prompt,
            "illustration_required": True,
        })
    plan = _base(title, "knowledge_reference", age_band, pages_data)
    plan["editorial_requirements"] = [
        "fact-check every statement against reputable age-appropriate sources",
        "add source notes and a bibliography before publication",
        "review local context, vocabulary and scientific accuracy",
    ]
    plan["content_status"] = "starter_fact_bank_requires_source_verification"
    return _save(output, plan)


STEM_ACTIVITIES = [
    ("Paper bridge test", "paper strips", "books as supports", "Place a paper strip between two stable book supports. Add one coin at a time and count how many it holds.", "Keep coins small and away from younger children; use a low stable surface.", "Compare how folding the paper changes its strength."),
    ("Shadow observation", "paper and pencil", "sunlight and a safe outdoor space", "With an adult, observe a shadow at different times and record whether it looks longer or shorter.", "Never look directly at the Sun. Stop outdoor activity in severe weather.", "Explain how the Sun's apparent position changes the direction and length of shadows."),
    ("Absorbency investigation", "small pieces of clean cloth and paper", "a few drops of water", "With adult help, place the same number of water drops on each material and compare what happens.", "Use only clean water; wipe spills immediately and keep water away from electrical items.", "Which material absorbed water fastest? What evidence supports your answer?"),
    ("Seed observation", "a bean seed", "damp cotton and a clear container", "With an adult, place a bean on damp cotton and observe it over several days. Keep the cotton damp, not flooded.", "Do not eat the seed or plant parts. Wash hands after handling materials.", "Record changes using words, dates or selected photographs; no drawing is required."),
    ("Floating and sinking", "large safe household objects", "a basin of water", "Ask an adult to supervise as you predict whether each object will float, then test one at a time.", "Use a shallow basin with adult supervision; keep water away from electrical devices.", "Sort results into float and sink groups, then explain one surprising result."),
    ("Sound vibrations", "a ruler", "a stable table edge", "With an adult, let a short section of a ruler extend over a table edge. Gently pluck it and listen.", "Do not flick the ruler toward anyone; keep fingers clear of edges.", "Change the overhang slightly and compare the sound."),
    ("Water filtering model", "clean sand and gravel", "a cut-free funnel or strainer and a container", "With an adult, pour muddy water through a model layer of gravel and sand and observe the result.", "Never drink filtered demonstration water. Adult prepares materials; avoid sharp cutting tools.", "Explain why clearer-looking water is not necessarily safe to drink."),
    ("Magnet investigation", "a child-safe magnet", "large paper clips and non-metal objects", "With an adult, test which objects are attracted to the magnet and sort the results.", "Keep magnets away from mouths and electronic devices; avoid small magnets with young children.", "Compare materials and identify a pattern in the results."),
]


def create_stem_plan(
    output: str | Path, title: str = "Curious Minds: Safe STEM Explorations",
    age_band: str = "6-8", pages: int = 8,
    variation_seed: int = 0,
) -> Path:
    """Create adult-supervised, low-risk STEM exploration plans with safety notes."""
    if age_band not in {"6-8", "9-10", "11-13"}:
        raise ValueError("STEM exploration supports age bands 6-8, 9-10 and 11-13")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("STEM books require at least 8 pages")
    if pages > len(STEM_ACTIVITIES):
        raise ValueError(f"STEM draft currently supports at most {len(STEM_ACTIVITIES)} distinct activities")
    activities = _varied(STEM_ACTIVITIES, variation_seed)
    pages_data = []
    for index in range(pages):
        name, materials, equipment, method, safety, reflect = activities[index % len(activities)]
        pages_data.append({
            "page_id": f"page-{index + 1:03d}", "heading": name,
            "materials": materials, "equipment": equipment,
            "method": method, "safety": safety, "reflect": reflect,
            "adult_supervision_required": True,
        })
    plan = _base(title, "stem_exploration", age_band, pages_data)
    plan["safety_policy"] = {
        "adult_supervision_required": True,
        "no_heat_flames_chemicals_or_power_tools": True,
        "no_consumption_of_experiment_outputs": True,
        "safety_review_required": True,
    }
    plan["editorial_requirements"] = [
        "risk-assess each activity for the intended age band",
        "verify materials and instructions before use",
        "include an adult guide and local emergency guidance where appropriate",
    ]
    return _save(output, plan)


COMIC_BEATS = [
    ("A strange sound", "Maya", "Did you hear that?", "A soft tapping comes from behind the garden wall."),
    ("A curious clue", "Kito", "Look! A little trail of bright blue feathers.", "The friends notice three feathers near a gate."),
    ("A careful plan", "Maya", "Let's tell Auntie and find out safely.", "Maya signals to the nearby adult before approaching."),
    ("A small surprise", "Auntie", "That sound is coming from the birdhouse.", "Auntie checks the birdhouse while the children watch."),
    ("Teamwork", "Kito", "The latch is stuck. Can you hold the torch?", "Auntie fixes the latch while the children help from a safe distance."),
    ("A happy ending", "Maya", "The little bird is safe. We did the right thing!", "The bird settles in its nest as everyone smiles."),
    ("A new lesson", "Auntie", "When we are unsure, we pause and ask for help.", "Auntie explains the importance of safe choices."),
    ("Closing scene", "Kito", "Next time, let's make a bird-watching list!", "The friends wave goodbye from the garden path."),
]


def create_comic_plan(
    output: str | Path, title: str = "Maya and Kito: The Garden Mystery",
    age_band: str = "6-8", pages: int = 8,
    variation_seed: int = 0,
) -> Path:
    """Create a panel-by-panel comic script; art remains an explicit placeholder."""
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("comic books require at least 8 pages")
    if pages > len(COMIC_BEATS):
        raise ValueError(f"comic script draft currently supports at most {len(COMIC_BEATS)} distinct scenes")
    beats = _varied(COMIC_BEATS, variation_seed)
    pages_data = []
    for index in range(pages):
        beat = beats[index % len(beats)]
        pages_data.append({
            "page_id": f"page-{index + 1:03d}",
            "heading": beat[0],
            "panels": [
                {"panel_number": 1, "visual": beat[3], "character": beat[1], "dialogue": beat[2]},
                {"panel_number": 2, "visual": "Show the other friend reacting with a clear expression and purposeful action.", "character": "Maya and Kito", "dialogue": "Let's work together."},
            ],
            "illustration_required": True,
        })
    plan = _base(title, "comic", age_band, pages_data)
    plan["visual_requirements"] = [
        "consistent character designs and readable panel order",
        "expressive acting and varied camera angles",
        "clear speech balloons with legible lettering",
        "no copyrighted characters or imitation of named artists",
    ]
    plan["content_status"] = "comic_script_with_unrendered_panel_art"
    return _save(output, plan)
