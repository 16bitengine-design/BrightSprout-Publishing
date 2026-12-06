"""Original, age-banded colouring-book plans with distinct illustration briefs."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

AGE_BANDS = {
    "3-5": (3, 5),
    "5-7": (5, 7),
    "7-9": (7, 9),
    "9-12": (9, 12),
    "11-13": (11, 13),
}

SCENES = [
    ("A friendly animal greeting", "A friendly animal standing in a welcoming pose among a few simple habitat details"),
    ("A cosy animal home", "A distinctive animal home with a clear entrance, windows or natural shelter details"),
    ("A family together", "A warm animal family scene with adults and young in a natural, caring interaction"),
    ("A playful moment", "Two different animals playing a simple cooperative game"),
    ("A tiny creature", "A close view of a small insect or garden creature on a large leaf"),
    ("A bird's nest", "A bird tending a carefully woven nest in a safe tree fork"),
    ("A butterfly garden", "Several different butterflies visiting large, clearly separated flowers"),
    ("A busy bee", "A bee collecting nectar from a flower with visible petals and leaves"),
    ("A growing seed", "A seed beginning to sprout, shown with soil, roots and first leaves"),
    ("A young plant", "A healthy young plant with recognisable roots, stem and leaves"),
    ("A tall tree", "A large tree with textured bark, branches, leaves and a small animal visitor"),
    ("A fruit harvest", "A basket of familiar fruits beside a fruit tree or garden plant"),
    ("A vegetable patch", "A neat vegetable patch with several recognisable vegetables growing"),
    ("A watering helper", "A child carefully watering plants with a small watering can"),
    ("A garden tool set", "A child-safe collection of gardening tools arranged neatly, without sharp tools"),
    ("A garden path", "A winding garden path bordered by flowers, stones and friendly small creatures"),
    ("A pond habitat", "A peaceful pond with reeds, lily pads, a frog and a dragonfly"),
    ("A riverbank habitat", "A clean riverbank with fish visible in the water and animals observing from a safe distance"),
    ("A woodland clearing", "A woodland clearing with varied trees, shrubs, flowers and animal tracks"),
    ("A savannah scene", "A broad African savannah scene with acacia trees and several native animals"),
    ("A mountain habitat", "A mountain landscape with a safe animal habitat and clear foreground details"),
    ("A rainy day", "Gentle rain falling over plants as animals shelter beneath broad leaves"),
    ("A sunny day", "A bright outdoor scene with a sun, clouds, flowers and animals enjoying the day"),
    ("A night sky", "A calm night scene with a moon, stars and nocturnal animals"),
    ("A helpful neighbour", "Two animal neighbours sharing useful garden items and helping one another"),
    ("A clean-up team", "Children and friendly animals collecting litter with gloves and a waste basket"),
    ("A bird feeder", "A simple bird feeder hanging from a branch with different birds visiting"),
    ("A nature pattern", "A pleasing arrangement of leaves, flowers, seed pods and natural shapes, all as recognisable objects"),
    ("A life cycle", "A simple, child-friendly butterfly life-cycle sequence with four clearly separated stages"),
    ("A habitat match", "Three different animals beside their suitable homes in a clear, uncluttered scene"),
    ("A community garden", "Children and adults working together in a shared garden with raised beds"),
    ("A garden celebration", "A cheerful harvest celebration with produce baskets, flowers and smiling animal friends"),
    ("A nature discovery", "A child using a magnifying glass to observe a ladybird on a leaf"),
    ("A caring action", "A child placing a shallow dish of clean water outside for wildlife in warm weather"),
    ("A growing collection", "A collection of seed packets, labelled pots and young plants arranged on a table"),
    ("A nature promise", "A group of children and animals celebrating a healthy, thriving green space"),
]


def _varied_scenes(variation_seed: int) -> list[tuple[str, str]]:
    if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
        raise ValueError("variation_seed must be an integer")
    return random.Random(variation_seed).sample(SCENES, k=len(SCENES))


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "brightsprout-colouring-book"


def create_colouring_book_plan(
    output: str | Path,
    title: str = "Colourful Creatures: Forest Friends",
    hero: str = "elephant",
    setting: str = "East African woodland",
    age_band: str = "5-7",
    page_count: int = 36,
    variation_seed: int = 0,
) -> Path:
    """Create a validated 36+ page colouring plan; artwork is generated separately."""
    if age_band not in AGE_BANDS:
        raise ValueError(f"Unsupported age band: {age_band}")
    if not isinstance(page_count, int) or isinstance(page_count, bool) or not 36 <= page_count <= 40:
        raise ValueError("Colouring books must contain 36–40 distinct interior illustration pages")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("A non-empty title is required")
    if not isinstance(hero, str) or not hero.strip() or not isinstance(setting, str) or not setting.strip():
        raise ValueError("Hero and setting must be non-empty")

    minimum_age, maximum_age = AGE_BANDS[age_band]
    scenes = _varied_scenes(variation_seed)
    pages: list[dict[str, Any]] = []
    for index in range(page_count):
        name, scene = scenes[index % len(scenes)]
        if index >= len(SCENES):
            scene = f"A fresh alternate composition of {scene.lower()}, with a new viewpoint and additional habitat details"
        scene_description = (
            f"{scene}. Setting: {setting}. Include {hero} as a recurring friendly guide only where it fits "
            "naturally. Compose one clear focal scene with a few supporting details, generous open areas, "
            "balanced page coverage and a pure white background. Use original character designs."
        )
        pages.append({
            "page_id": f"page-{index + 1:03d}",
            "page_title": name,
            "page_text": f"Colour the {name.lower()} and notice the details.",
            "activity_instruction": "Colour the picture. Look carefully at the shapes, patterns and living things.",
            "scene_description": scene_description,
            "illustration_brief": (
                "Print-ready children's colouring illustration; pure black clean outlines on a pure white "
                "background; no colour, grey shading, gradients, text, lettering, borders or filled black areas; "
                "large closed shapes, varied line weight, clear silhouette, age-appropriate detail and uncluttered composition. "
                + scene_description
            ),
        })

    plan = {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title.strip(),
        "category": "colouring",
        "book_type": "colouring",
        "age_range": {"min_age": minimum_age, "max_age": maximum_age},
        "age_band": age_band,
        "trim_size": "A5",
        "minimum_pages": 36,
        "pages": pages,
        "companion_edition": {
            "type": "colour_reference",
            "required": True,
            "description": "A matching colour-reference edition using the same composition on every page.",
        },
        "production_notes": {
            "artwork_provider": "fal.ai",
            "artwork_only": True,
            "artwork_status": "not_generated",
            "commercially_ready": False,
            "print_ready": False,
            "visual_editorial_review_required": True,
            "copyright_note": "Original scene briefs and original character direction; no existing protected characters or artwork requested.",
        },
    }
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
