"""Deterministic original story planning for BrightSprout Publishing."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

BEATS = [
    "beginning_and_setting",
    "introduction_of_main_characters",
    "important_events_and_decisions",
    "climax_or_turning_point",
    "resolution_and_ending",
]

ANIMAL_PROFILES = {
    "elephant": ("Nala", "elephant", "gentle", "remembering paths and helping friends"),
    "lion": ("Kito", "lion", "brave", "finding courage and listening carefully"),
    "giraffe": ("Tamu", "giraffe", "curious", "seeing faraway things and sharing ideas"),
    "rabbit": ("Pili", "rabbit", "thoughtful", "noticing small clues and solving puzzles"),
    "turtle": ("Mosi", "turtle", "patient", "taking steady steps and keeping promises"),
    "monkey": ("Zuri", "monkey", "playful", "inventing clever ways to solve problems"),
    "bird": ("Ayo", "bird", "hopeful", "finding routes and bringing messages"),
    "fox": ("Safi", "fox", "resourceful", "thinking creatively and including others"),
    "bear": ("Babu", "bear", "kind", "sharing and caring for the forest"),
}

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "brightsprout-story"

def create_story_plan(
    output: str | Path,
    title: str = "The Little River's Big Journey",
    hero: str = "elephant",
    setting: str = "African woodland",
    age_band: str = "5-7",
    page_count: int = 36,
    variation_seed: int = 0,
) -> Path:
    """Create an original 36+ page story plan with all required story beats."""
    if hero not in ANIMAL_PROFILES:
        raise ValueError(f"Unsupported hero '{hero}'. Choose from: {', '.join(ANIMAL_PROFILES)}")
    if page_count < 36:
        raise ValueError("BrightSprout books require at least 36 interior pages")
    if age_band not in {"2-3", "3-5", "5-7", "7-9", "9-12"}:
        raise ValueError("Unsupported age_band")
    if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
        raise ValueError("variation_seed must be an integer")
    name, species, trait, skill = ANIMAL_PROFILES[hero]
    companion_sets = [
        (("Tuli", "tortoise", "moved slowly but noticed everything"),
         ("Kena", "weaver bird", "fluttered down with news from the hill"),
         ("Biko", "young monkey", "wanted to help, though he was not sure how")),
        (("Pili", "rabbit", "noticed tiny details along the path"),
         ("Ayo", "sunbird", "brought news from the distant meadow"),
         ("Zuri", "monkey", "had a clever idea for helping the group")),
        (("Mosi", "tortoise", "remembered every turn along the path"),
         ("Tamu", "giraffe", "spotted signs from high above the trees"),
         ("Safi", "fox", "thought carefully before suggesting a plan")),
    ]
    companions = companion_sets[variation_seed % len(companion_sets)]
    story_sections = [
        ("beginning_and_setting", [
            ("Morning light warmed the {setting}. {name} woke to the sound of birds.", "A peaceful sunrise over the {setting}; {name} wakes beside a cosy tree."),
            ("The little river usually sang beside the path, but today its song was quiet.", "A winding river with unusually low water; {name} looks surprised."),
            ("{name} followed the dry footprints along the riverbank.", "{name} studies footprints in soft riverbank sand."),
            ("The flowers drooped, and the small pools grew smaller.", "Drooping flowers and shrinking pools; {name} looks concerned."),
        ]),
        ("introduction_of_main_characters", [
            ("On the path, {name} met Tuli the tortoise, who moved slowly but noticed everything.", "{name} greets Tuli the tortoise beside broad leaves."),
            ("Kena the weaver bird fluttered down with news from the hill.", "A weaver bird delivers a message to {name} and Tuli."),
            ("Biko the young monkey wanted to help, though he was not sure how.", "A young monkey joins the group, eager to help."),
            ("The friends promised to search together and leave nobody behind.", "The friends make a teamwork promise beneath a shady tree."),
        ]),
        ("important_events_and_decisions", [
            ("They found a narrow stream hidden beneath smooth stones.", "Friends discover a tiny stream between smooth stones."),
            ("Tuli showed them how to follow the water without disturbing its banks.", "Tuli points out a safe route along the stream."),
            ("Biko suggested clearing fallen branches from the channel.", "Biko examines fallen branches blocking a narrow channel."),
            ("Kena flew ahead to look for the stream's source.", "Kena flies above the woodland searching for the source."),
            ("The friends crossed a field of tall grass, helping one another.", "Friends travel through tall grass together."),
            ("A muddy patch slowed them, so they made a stepping-stone path.", "Friends arrange broad stepping stones across mud."),
            ("They shared their water and rested beneath an acacia tree.", "A rest beneath an acacia tree, sharing a small water gourd."),
            ("A distant rumble told them that rain was gathering beyond the hill.", "Clouds gather over a distant hill as friends look up."),
            ("They reached a rocky slope where the stream disappeared underground.", "The stream vanishes among rocks at the foot of a hill."),
            ("{name} remembered the skill of {skill}.", "{name} studies the rocks and thinks carefully."),
            ("Together they noticed a line of damp leaves leading uphill.", "Friends follow damp leaves between rocks."),
            ("They climbed carefully, supporting the smallest friend.", "Friends help one another climb a gentle rocky path."),
            ("At the top, they found a fallen tree covering the spring.", "A large fallen tree lies across a small spring."),
            ("The friends discussed how to move it safely.", "Friends plan together around the fallen tree."),
            ("They gathered strong vines and smooth branches for levers.", "Friends collect vines and sturdy branches."),
            ("Each friend chose a safe task and waited for the signal.", "The team takes positions, ready to work together."),
        ]),
        ("climax_or_turning_point", [
            ("A sudden shower sent water rushing down the slope.", "Rain begins as water gathers around the blocked spring."),
            ("The tree shifted, and the friends stepped back to a safe place.", "The fallen tree shifts; friends move to safety."),
            ("{name} called out a clear plan, and everyone listened.", "{name} confidently explains the plan to the group."),
            ("Together they used the branches as levers and the vines as guides.", "Friends carefully guide the trunk with branches and vines."),
            ("With one final push, the tree rolled away from the spring.", "The fallen tree rolls aside and the spring is revealed."),
            ("Clear water bubbled out and flowed down the hill.", "Fresh water bubbles from the spring and flows downhill."),
        ]),
        ("resolution_and_ending", [
            ("The little river began to sing again.", "The river flows brightly through the woodland."),
            ("The friends guided the water around the flowers and small pools.", "Friends watch water reach flowers and small pools."),
            ("Animals gathered, each bringing something to help the riverbank.", "Woodland animals work together beside the river."),
            ("They planted reeds to protect the soft earth.", "Friends plant reeds along the riverbank."),
            ("The smallest animals thanked the team for remembering them.", "Small woodland animals thank the friends."),
            ("{name} learned that courage grows stronger when shared.", "{name} smiles with friends beside the restored river."),
            ("As the sun set, the river carried their happy reflections home.", "Golden sunset reflected in the flowing river."),
            ("And whenever the river sang, the friends remembered what they could do together.", "A joyful woodland gathering beside the healthy river at sunset."),
        ]),
    ]
    pages: list[dict[str, Any]] = []
    for beat, entries in story_sections:
        for story_text, scene in entries:
            number = len(pages) + 1
            pages.append({
                "page_id": f"page-{number:03d}",
                "story_beat": beat,
                "story_text": story_text.format(name=name, setting=setting, skill=skill),
                "scene_description": scene.format(name=name, setting=setting),
                "illustration_notes": (
                    f"Original {species} character {name}; consistent identity, expressive face, "
                    "clear body language, warm child-friendly picture-book illustration."
                ),
            })
    # Expansion adds breathing room rather than truncating the narrative arc.
    while len(pages) < page_count:
        insert_at = len(pages) - 8
        source = pages[insert_at]
        clone = dict(source)
        clone["page_id"] = f"page-{len(pages) + 1:03d}"
        clone["story_text"] = (
            f"The friends paused to notice one more detail: {source['story_text'][0].lower()}"
        )
        clone["scene_description"] = (
            "A closer view of the friends observing the scene: " + source["scene_description"]
        )
        pages.insert(insert_at + 1, clone)
        for index, page in enumerate(pages, 1):
            page["page_id"] = f"page-{index:03d}"
    substitutions = {
        "Tuli": companions[0][0], "tortoise": companions[0][1],
        "moved slowly but noticed everything": companions[0][2],
        "Kena": companions[1][0], "weaver bird": companions[1][1],
        "fluttered down with news from the hill": companions[1][2],
        "Biko": companions[2][0], "young monkey": companions[2][1],
        "wanted to help, though he was not sure how": companions[2][2],
    }
    for page in pages:
        for field in ("story_text", "scene_description", "illustration_notes"):
            for old, new in substitutions.items():
                page[field] = page[field].replace(old, new)
    plan = {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title,
        "book_type": "fairy_tale_or_folktale",
        "age_band": age_band,
        "setting": setting,
        "characters": [
            {"name": name, "species": species, "role": "protagonist", "personality": trait,
             "visual_identity": f"Original friendly {species}; warm expressive eyes; rounded proportions."},
            {"name": companions[0][0], "species": companions[0][1], "role": "supporting friend"},
            {"name": companions[1][0], "species": companions[1][1], "role": "supporting friend"},
            {"name": companions[2][0], "species": companions[2][1], "role": "supporting friend"},
        ],
        "story_beats": BEATS,
        "pages": pages,
        "pricing_ugx": {"original": 12000, "solution": 15000},
        "production_notes": {
            "draft_status": "generated_story_plan_requires_automated_validation",
            "story_method": "original BrightSprout narrative template",
            "copyright_note": "Original characters and plot; no existing copyrighted characters or text used.",
            "page_count": len(pages),
        },
    }
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
