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

    if variation_seed % 3 == 1:
        story_sections = [
            ("beginning_and_setting", [
                ("Morning light warmed the {setting}. {name} noticed that the rainwater jars were nearly empty.", "Sunrise over the {setting}; {name} checks nearly empty rainwater jars."),
                ("The garden soil had become hard, and young plants were beginning to droop.", "Dry garden beds and drooping seedlings."),
                ("A folded planting note had blown beneath a bench.", "A folded paper lies beneath a garden bench."),
                ("The note showed an old rainwater route that no one used any more.", "A simple old water-channel sketch on a note."),
            ]),
            ("introduction_of_main_characters", [
                ("{name} met Tuli, who remembered the garden before the dry seasons.", "{name} talks with Tuli beside the garden."),
                ("Kena arrived with news that the hillside tank still held some water.", "Kena the bird arrives with a message from the hill."),
                ("Biko offered to help, but the friends agreed to ask the village elder first.", "Biko joins the group as they prepare to ask an elder."),
                ("The friends promised to make a careful plan and share the work.", "Friends make a teamwork plan beneath a tree."),
            ]),
            ("important_events_and_decisions", [
                ("The elder showed them the old channel and explained where it began.", "An elder points to an old rainwater channel."),
                ("The group found leaves and soil blocking the shallow channel.", "Leaves and soil block a shallow channel."),
                ("They marked the blocked places without entering unsafe ground.", "Friends mark safe places along the channel."),
                ("Tuli explained how water should flow gently towards the garden.", "Tuli shows the gentle slope towards the garden."),
                ("Kena spotted a cracked jar near the storage shelter.", "Kena points out a cracked storage jar."),
                ("The friends told the elder instead of trying to lift it themselves.", "Friends speak with the elder beside the cracked jar."),
                ("The elder arranged safe tools and adult help for the work.", "Adults prepare suitable tools for clearing the channel."),
                ("The friends collected only light leaves and loose twigs.", "Children gather light leaves and twigs safely."),
                ("They placed the collected plant matter in a compost area.", "A tidy compost area beside the garden."),
                ("A small test pour showed where the channel still leaked.", "A careful water test reveals a small leak."),
                ("The elder showed them how to guide water around the damaged edge.", "An adult demonstrates a safe channel repair."),
                ("The friends carried labels to mark the new water route.", "Children place clear labels beside the channel."),
                ("They checked that the route did not cross the walking path.", "A clear walking path beside the water channel."),
                ("The group made a simple watering timetable for the seedlings.", "A watering timetable on a garden noticeboard."),
                ("Each friend chose a fair task and promised to save water.", "Friends agree on fair jobs and careful water use."),
                ("Clouds gathered beyond the hill as the channel was made ready.", "Clouds gather above the restored channel."),
            ]),
            ("climax_or_turning_point", [
                ("The first rain began, and water entered the channel.", "First rain flows into the channel."),
                ("A small branch floated towards the narrow bend.", "A branch drifts towards a bend in the channel."),
                ("The children stepped back while the elder cleared it safely.", "An adult safely removes the branch as children watch."),
                ("The water travelled around the bend without flooding the path.", "Water flows through the channel beside a dry path."),
                ("It reached the garden jars and filled them slowly.", "Rainwater fills clean storage jars."),
                ("The seedlings lifted their leaves after a careful watering.", "Healthy seedlings receive a gentle watering."),
            ]),
            ("resolution_and_ending", [
                ("The garden began to look green again.", "Green seedlings grow in the garden."),
                ("The friends shared the water timetable with their neighbours.", "Friends show neighbours the watering timetable."),
                ("The elder thanked everyone for planning before the rain arrived.", "The elder thanks the group."),
                ("The children learned that small repairs can protect a shared resource.", "Friends look at the repaired water channel."),
                ("They planted suitable grasses beside the channel to protect the soil.", "Native grasses grow beside the channel."),
                ("The garden produced food for the community.", "Families harvest vegetables from the garden."),
                ("The friends promised to check the channel after every heavy shower.", "Friends inspect the channel with an adult after rain."),
                ("And the garden flourished because the whole community cared for it.", "A joyful community garden beneath a bright sky."),
            ]),
        ]
    elif variation_seed % 3 == 2:
        story_sections = [
            ("beginning_and_setting", [
                ("A heavy storm crossed the {setting} during the night.", "Storm clouds pass over the {setting}."),
                ("By morning, the little river was rushing faster than usual.", "A fast-flowing river after heavy rain."),
                ("The path beside the river had begun to wash away.", "A washed riverbank beside a public path."),
                ("{name} knew that the small animals needed a safer route.", "{name} looks concerned at the damaged riverbank."),
            ]),
            ("introduction_of_main_characters", [
                ("{name} met Tuli, who knew the safest high ground.", "{name} meets Tuli on higher ground."),
                ("Kena flew in with news from animals near the old crossing.", "Kena brings a message from the far riverbank."),
                ("Biko wanted to rush across, but the friends stopped and thought.", "Biko pauses as friends point out the dangerous water."),
                ("They agreed to tell the elder and keep everyone away from the fast water.", "Friends speak with an elder from a safe place."),
            ]),
            ("important_events_and_decisions", [
                ("The elder asked everyone to use the marked high path.", "An elder points to the marked high path."),
                ("The friends helped place clear warning signs beside the river.", "Warning signs beside a fast-flowing river."),
                ("They counted the small animals waiting on the far side.", "Small animals wait together on higher ground."),
                ("Kena carried a message to the families beyond the bend.", "Kena flies over the river carrying a message."),
                ("Tuli found an old route that stayed well above the water.", "Tuli points to a higher route through the grass."),
                ("The friends checked the route with the elder before guiding anyone.", "An adult checks the high path with the friends."),
                ("They moved loose stones away from the walking route.", "Adults clear loose stones from a safe path."),
                ("Biko noticed that one warning sign had fallen flat.", "Biko notices a fallen warning sign."),
                ("The group asked an adult to secure it again.", "An adult safely fixes the warning sign."),
                ("They gathered dry branches for a simple path marker.", "Children gather small dry branches away from the river."),
                ("The elder explained why nobody should enter the fast water.", "An elder explains river safety to the group."),
                ("The friends guided the smallest animals along the high route.", "Friends guide small animals along a safe high path."),
                ("They paused at a sheltered place until the rain eased.", "Animals rest at a sheltered place away from the river."),
                ("The river carried branches past the old crossing.", "Branches float downstream past the damaged crossing."),
                ("The friends recorded where the bank needed help later.", "A simple drawing marks the damaged bank."),
                ("The elder organised a community check for the next morning.", "Neighbours plan a supervised riverbank check."),
            ]),
            ("climax_or_turning_point", [
                ("A fresh surge reached the old crossing.", "A surge of water reaches the damaged crossing."),
                ("The friends heard a small animal calling from the safe high bank.", "A small animal calls from a safe raised bank."),
                ("They told the elder, who brought trained helpers.", "Friends alert the elder and trained helpers arrive."),
                ("The helpers guided the animal along the marked high route.", "Helpers guide the animal to safety along the high route."),
                ("Everyone stayed away from the water until it slowed.", "The group waits safely as the river begins to slow."),
                ("The river settled, leaving the community ready to repair the bank.", "The river calms beside the damaged bank."),
            ]),
            ("resolution_and_ending", [
                ("The friends helped the elder make a plan for restoring the path.", "Friends and elder plan a safe riverbank restoration."),
                ("Neighbours planted suitable grasses where the soil was bare.", "Neighbours plant grasses along the bank."),
                ("The community placed stronger signs near the crossing.", "Clear river safety signs stand beside the path."),
                ("The small animals used the high route until the crossing was repaired.", "Small animals travel along the safe raised path."),
                ("The friends learned that asking for help is part of being brave.", "Friends listen to the elder and smile."),
                ("They promised to respect warning signs after every storm.", "A warning sign stands clearly after the storm."),
                ("The river flowed calmly through the green valley again.", "A calmer river winds through a green valley."),
                ("And the friends remembered that a safe community looks after every neighbour.", "A peaceful gathering of woodland friends at sunset."),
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
