"""Genre-specific storybook planning for the general-purpose BrightSprout engine.

This creates a structured first-draft plan, not publication-ready prose. Every page
has a distinct narrative purpose and scene brief; later stages must assess literary
quality, age suitability, originality and illustration continuity.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

AGE_LABELS = {
    "0-2": (0, 2),
    "3-5": (3, 5),
    "6-8": (6, 8),
    "9-10": (9, 10),
    "11-13": (11, 13),
}

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "untitled-story"

def _sentences(hero: str, friend: str, setting: str, variation_seed: int = 0) -> list[tuple[str, str, str]]:
    beats = [
        ("opening", f"At sunrise in {setting}, {hero} noticed something unusual near the path.", f"Establish {setting} at sunrise; {hero} notices a mysterious clue."),
        ("opening", f"The clue was a tiny blue feather, resting beside a trail of shining drops.", "Close view of a blue feather and shining drops on the ground."),
        ("character", f"{hero} invited {friend} to help discover where the feather had come from.", f"{hero} asks {friend} for help; show warm expressions."),
        ("character", f"{friend} had a different idea, so the two friends compared what they had noticed.", f"The friends point out different clues and listen to one another."),
        ("rising_action", f"The trail led through a quiet grove, where the leaves rustled above them.", "The friends carefully follow the trail through a leafy grove."),
        ("rising_action", f"They found a small wooden gate that would not open.", "A small closed wooden gate blocks the path."),
        ("rising_action", f"{hero} wanted to hurry, but {friend} suggested looking for a safe way around.", f"{friend} calmly suggests a safer route; {hero} listens."),
        ("rising_action", f"Behind a wide rock, they discovered a narrow path covered in soft moss.", "A moss-covered path curves around a broad rock."),
        ("rising_action", f"A gentle stream crossed the path, and the friends searched for a safe crossing.", "A shallow stream crosses the path; friends inspect it."),
        ("rising_action", f"They placed flat stones carefully and crossed one at a time.", "The friends cross a shallow stream using stable flat stones."),
        ("turning_point", f"On the other side, they heard a faint call coming from a patch of reeds.", "Tall reeds beside the stream; the friends hear a call."),
        ("turning_point", f"The feather's owner was waiting there, unable to find the way home.", "A small bird waits among the reeds, looking worried."),
        ("turning_point", f"A sudden breeze scattered the clues, and the friends had to remember the route.", "Wind scatters a few leaves; friends pause and think."),
        ("turning_point", f"{hero} remembered the shining drops and recognised the stream bend.", f"{hero} spots the familiar stream bend and shares the idea."),
        ("resolution", f"Together, the friends guided the little bird along the safe path.", "The friends guide the little bird along the familiar trail."),
        ("resolution", f"When they reached home, the bird thanked them with a cheerful song.", "The bird reunites with its family and sings happily."),
        ("ending", f"{hero} and {friend} returned home, proud that they had listened and worked together.", "The two friends walk home together in warm evening light."),
        ("ending", "From that day on, they remembered that careful thinking and kindness make a strong team.", "A peaceful closing scene with friends beneath the evening sky."),
    ]
    # Keep the complete plot arc intact while varying its central mystery.
    motifs = [
        ("feather", "bird", "shining drops", "reeds"),
        ("shell", "turtle", "tiny footprints", "broad leaves"),
        ("red ribbon", "rabbit", "small pawprints", "flower beds"),
    ]
    motif = motifs[variation_seed % len(motifs)]
    replacements = {"feather": motif[0], "bird": motif[1],
                     "shining drops": motif[2], "reeds": motif[3]}
    varied = []
    for beat, story_text, scene in beats:
        for old, new in replacements.items():
            story_text = story_text.replace(old, new)
            scene = scene.replace(old, new)
        varied.append((beat, story_text, scene))
    return varied

def _toddler_sentences(hero: str, friend: str, setting: str, variation_seed: int = 0) -> list[tuple[str, str, str]]:
    """Very short shared-reading phrases and single-focus scenes for ages 0-2."""
    discoveries = [
        ("feather", "A little bird.", "A single small bird sits clearly on a low branch."),
        ("shell", "A little turtle.", "A small turtle rests on a soft garden path."),
        ("red leaf", "A bright red leaf.", "One red leaf rests on a patch of green grass."),
    ]
    discovery = discoveries[variation_seed % len(discoveries)]
    return [
        ("hello", f"Hello, {hero}!", f"Large friendly portrait of {hero} waving in {setting}."),
        ("notice", f"Look! A {discovery[0]}.", f"A clear close-up of {discovery[0]} in {setting}."),
        ("animal", discovery[1], discovery[2]),
        ("friendship", f"{friend} is here.", f"{friend} arrives beside {hero}; both look welcoming."),
        ("nature", "Green leaves.", "Large simple leaves sway gently in the garden."),
        ("touch", "Soft, soft grass.", "A clear patch of soft grass with a few flowers."),
        ("movement", "Follow the path.", f"{hero} and {friend} walk along a simple garden path."),
        ("water", "Splash! Splash!", "A small clean stream sparkles in the sunlight."),
        ("discovery", "A tiny nest.", "A small safe nest rests on a branch with a bird nearby."),
        ("kindness", "Help a friend.", f"{hero} and {friend} gently help the little bird."),
        ("home", "Home again.", f"The two friends wave goodbye in {setting}."),
        ("goodnight", "Good night, friends.", "A peaceful evening sky above a cosy garden."),
    ]


def create_storybook_plan(
    output: str | Path,
    title: str,
    hero: str,
    friend: str,
    setting: str,
    age_band: str = "6-8",
    page_count: int = 18,
    characters: list[dict[str, Any]] | None = None,
    variation_seed: int = 0,
) -> Path:
    """Create a general-purpose storybook plan with age metadata and a complete arc."""
    for field, value in (("title", title), ("hero", hero), ("friend", friend), ("setting", setting)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be a non-empty string")
    if age_band not in AGE_LABELS:
        raise ValueError(f"age_band must be one of: {', '.join(AGE_LABELS)}")
    if not isinstance(page_count, int) or isinstance(page_count, bool) or page_count < 8:
        raise ValueError("storybook page_count must be an integer of at least 8")
    low, high = AGE_LABELS[age_band]
    if age_band == "0-2":
        if page_count == 18:
            page_count = 12
        if page_count > 12:
            raise ValueError("age 0-2 picture books support 8 to 12 short pages")
        if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
            raise ValueError("variation_seed must be an integer")
        beats = _toddler_sentences(hero.strip(), friend.strip(), setting.strip(), variation_seed)
    else:
        if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
            raise ValueError("variation_seed must be an integer")
        beats = _sentences(hero.strip(), friend.strip(), setting.strip(), variation_seed)
    pages: list[dict[str, Any]] = []
    for index in range(page_count):
        beat, story_text, scene = beats[index % len(beats)]
        if index >= len(beats):
            story_text = f"{hero.strip()} and {friend.strip()} remembered an important detail from their journey: {story_text}"
            scene = f"New visual composition, not a repeated pose: {scene}"
        pages.append({
            "page_id": f"page-{index + 1:03d}",
            "page_number": index + 1,
            "story_beat": beat,
            "text": story_text,
            "scene_description": scene,
            "illustration_required": True,
        })
    companion = (
        [("little bird", "bird"), ("little turtle", "turtle"), ("garden leaf", "leaf")][variation_seed % 3]
        if age_band == "0-2" else
        [("little bird", "bird"), ("little turtle", "turtle"), ("little rabbit", "rabbit")][variation_seed % 3]
    )
    plan = {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title.strip(),
        "category": "storybook",
        "age_range": {"min_age": low, "max_age": high},
        "trim_size": "A5",
        "characters": characters or [
            {"name": hero.strip(), "species": "child_a", "role": "lead child character"},
            {"name": friend.strip(), "species": "child_b", "role": "supporting child character"},
            {
                "name": companion[0],
                "species": companion[1],
                "role": "story character",
            },
        ],
        "pages": pages,
        "companion_edition": None,
        "production_status": "draft_requires_editorial_and_illustration_quality_checks",
        "reader_support": (
            {"shared_reading": True, "one_short_phrase_per_page": True,
             "single_visual_focus": True, "high_contrast_illustration_recommended": True,
             "age_band_note": "Adult-supported reading for ages 0-2"}
            if age_band == "0-2" else
            {"shared_reading": True, "age_band_note": "Read aloud and vocabulary review recommended"}
        ),
        "quality_gates": [
            "review story arc and age-appropriate vocabulary",
            "check originality and factual claims where applicable",
            "verify page-to-page character and setting continuity",
            "inspect every final illustration and print layout",
        ],
    }
    from brightsprout.book_types import validate_book_plan
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
