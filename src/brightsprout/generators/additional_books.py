"""Additional category-specific first-draft generators.

The generators create structured original drafts for book families that do not
fit the story, maths, puzzle, early-learning, reference, STEM or comic engines.
They never ask children to create freehand drawings. Content is explicitly
labelled as a draft and remains subject to age, editorial and pedagogical review.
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
    """Deterministically reorder independent content cards using the supplied seed."""
    if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
        raise ValueError("variation_seed must be an integer")
    return random.Random(variation_seed).sample(items, k=len(items))


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "brightsprout-book"


def _save(output: str | Path, title: str, category: str, age_band: str,
          pages: list[dict[str, Any]], **metadata: Any) -> Path:
    from brightsprout.book_types import validate_book_plan

    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    if age_band not in AGE_BANDS:
        raise ValueError(f"age_band must be one of: {', '.join(AGE_BANDS)}")
    low, high = AGE_BANDS[age_band]
    plan: dict[str, Any] = {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title.strip(),
        "category": category,
        "age_range": {"min_age": low, "max_age": high},
        "trim_size": "A5",
        "pages": pages,
        "production_status": "draft_requires_age_editorial_and_layout_review",
    }
    plan.update(metadata)
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def create_fairy_tale_plan(
    output: str | Path, title: str = "The Little River's Big Journey",
    hero: str = "elephant", setting: str = "African woodland",
    age_band: str = "5-7", pages: int = 36,
    variation_seed: int = 0,
) -> Path:
    """Create a complete 36+ page original fable with every story beat covered."""
    age_ranges = {
        "3-5": (3, 5),
        "5-7": (5, 7),
        "7-9": (7, 9),
        "9-12": (9, 12),
    }
    if age_band not in age_ranges:
        raise ValueError(f"fairy-tale/folktale age_band must be one of: {', '.join(age_ranges)}")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 36:
        raise ValueError("fairy-tale and folktale drafts require at least 36 pages")
    from brightsprout.story_planner import create_story_plan

    temporary = Path(output).with_name(Path(output).stem + ".legacy-story-source.json")
    create_story_plan(temporary, title, hero, setting, age_band, pages, variation_seed=variation_seed)
    source = json.loads(temporary.read_text(encoding="utf-8"))
    temporary.unlink(missing_ok=True)
    low, high = age_ranges[age_band]
    pages_data = [
        {
            "page_id": page["page_id"],
            "page_number": index + 1,
            "story_beat": page["story_beat"],
            "text": page["story_text"],
            "scene_description": page["scene_description"],
            "illustration_required": True,
            "illustration_notes": page.get("illustration_notes", ""),
        }
        for index, page in enumerate(source["pages"])
    ]
    plan = {
        "schema_version": 1,
        "book_id": source["book_id"],
        "title": source["title"],
        "category": "fairy_tale_folktale",
        "age_range": {"min_age": low, "max_age": high},
        "trim_size": "A5",
        "setting": source["setting"],
        "characters": source["characters"],
        "story_beats": source["story_beats"],
        "pages": pages_data,
        "companion_edition": None,
        "pricing_ugx": source["pricing_ugx"],
        "story_completeness": {
            "all_required_beats_present": True,
            "all_required_beats_illustrated": True,
            "minimum_page_count": 36,
            "premium_pricing": True,
        },
        "production_status": "complete_story_draft_requires_editorial_and_final_illustrations",
    }
    from brightsprout.book_types import validate_book_plan
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def create_picture_book_plan(
    output: str | Path, title: str = "A Feather for Mina",
    hero: str = "Mina", friend: str = "Toto",
    setting: str = "a quiet woodland garden",
    age_band: str = "3-5", pages: int = 12,
    variation_seed: int = 0,
) -> Path:
    """Create an illustrated picture-book narrative plan for ages 0–13."""
    from brightsprout.generators.storybooks import create_storybook_plan

    temporary = Path(output).with_name(Path(output).stem + ".storybook-source.json")
    create_storybook_plan(temporary, title, hero, friend, setting, age_band, pages, variation_seed=variation_seed)
    plan = json.loads(temporary.read_text(encoding="utf-8"))
    temporary.unlink(missing_ok=True)
    plan["category"] = "picture_book"
    plan["picture_book_design"] = {
        "illustration_density": "high",
        "text_to_image_balance": "age_banded",
        "read_aloud_support": True,
        "final_artwork_required": True,
    }
    plan["production_status"] = "draft_requires_story_editorial_and_final_illustrations"
    from brightsprout.book_types import validate_book_plan
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


BEGINNER_READER_STORY = [
    ("A New Day", "Mina sees a red kite near the big tree.", "Mina looks up and spots a bright kite."),
    ("A Helpful Friend", "Toto comes to help Mina.", "Toto joins Mina beneath the tree."),
    ("The Kite Moves", "The wind lifts the kite over the grass.", "The kite rises as the friends watch."),
    ("A Little Problem", "The kite lands beside a low bush.", "The kite rests safely beside a bush."),
    ("A Careful Plan", "Mina and Toto ask an adult to help.", "The friends speak with a nearby adult."),
    ("Working Together", "The adult helps them reach the kite safely.", "The adult retrieves the kite while the children wait."),
    ("Back in the Sky", "The kite flies high again.", "The kite floats above the field."),
    ("A Happy Ending", "Mina and Toto smile. They helped each other.", "The friends wave beneath the flying kite."),
]


def create_beginner_reader_plan(
    output: str | Path, title: str = "Mina and the Red Kite",
    age_band: str = "6-8", pages: int = 8, variation_seed: int = 0,
) -> Path:
    """Create a short, sequential reader with controlled vocabulary and picture cues."""
    if age_band not in {"3-5", "6-8"}:
        raise ValueError("beginner readers support age bands 3-5 and 6-8")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("beginner readers require at least 8 pages")
    if pages > len(BEGINNER_READER_STORY):
        raise ValueError(f"beginner-reader draft currently supports at most {len(BEGINNER_READER_STORY)} distinct pages")
    if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
        raise ValueError("variation_seed must be an integer")
    reader_variants = [
        {"kite": "paper boat", "Kite": "Paper boat", "tree": "pond", "Tree": "Pond", "flies": "floats"},
        {"kite": "yellow ball", "Kite": "Yellow ball", "tree": "playground", "Tree": "Playground", "flies": "rolls"},
        {"kite": "red kite", "Kite": "Red kite", "tree": "big tree", "Tree": "Big tree", "flies": "flies"},
    ]
    replacements = reader_variants[variation_seed % len(reader_variants)]
    result = []
    for index in range(pages):
        heading, text, scene = BEGINNER_READER_STORY[index % len(BEGINNER_READER_STORY)]
        for old, new in replacements.items():
            heading = heading.replace(old, new)
            text = text.replace(old, new)
            scene = scene.replace(old, new)
        result.append({
            "page_id": f"page-{index + 1:03d}",
            "heading": heading,
            "story_text": text,
            "illustration_brief": scene,
            "reading_support": {
                "read_aloud": True,
                "focus_words": [word.strip(".,") for word in text.split() if len(word.strip(".,").lower()) <= 4][:5],
            },
        })
    return _save(
        output, title, "beginner_reader", age_band, result,
        characters=[{"name": "Mina", "species": "child_a", "role": "lead reader character"}],
        reading_design={"short_sentences": True, "read_aloud_support": True,
                        "illustration_density": "high", "review_required": True},
    )


CHAPTER_BEATS = [
    ("The Old Map", "A folded map appears inside a library book, showing a path to a place called Whispering Hill."),
    ("A Strange Mark", "Nia notices that one mark on the map matches a symbol carved into the school gate."),
    ("The Team", "Nia asks her careful friend Sam and their curious cousin Jo to help investigate."),
    ("A First Clue", "The friends find a blue stone near the old footbridge, exactly where the map predicts."),
    ("The Wrong Turn", "A shortcut leads them to a fenced field, so they stop and choose the public path."),
    ("A Message in Leaves", "A pattern of fallen leaves points towards the community garden."),
    ("The Garden Keeper", "The garden keeper recognises the map and explains that it marks an old nature trail."),
    ("A Missing Page", "The map seems incomplete; a torn corner hides the next direction."),
    ("A Library Search", "The friends compare old local books and find a picture of the missing symbol."),
    ("The Rain Arrives", "Rain begins, and the group shelters safely while protecting the map."),
    ("A New Detail", "The wet paper reveals a faint line that was difficult to see before."),
    ("The Hill Path", "The friends follow the marked public trail with an adult and reach the foot of the hill."),
    ("A Difficult Choice", "A narrow unmarked track looks shorter, but the friends stay on the safe trail."),
    ("The Stone Circle", "At the top they discover a small circle of stones arranged around a young tree."),
    ("The Hidden Note", "A weatherproof note explains that the place was created for the whole community."),
    ("The Real Treasure", "The note describes a collection of memories, not gold or jewels."),
    ("A Familiar Name", "One memory mentions a teacher who still works at their school."),
    ("A Conversation", "The teacher explains how pupils planted the tree many years ago."),
    ("A Community Story", "The friends learn how neighbours cared for the hill and its wildlife."),
    ("A Better Idea", "They decide to share the story and invite others to protect the trail."),
    ("Preparing the Exhibit", "The school helps the friends prepare a small display using copied photographs and captions."),
    ("The Open Day", "Families visit the display and add memories with the teacher's help."),
    ("A Promise", "The friends promise to keep the trail clean and respect plants and animals."),
    ("The Map Continues", "A new blank space on the map invites the next class to record another community memory."),
]


CHAPTER_BEAT_VARIANTS = [
    CHAPTER_BEATS,
    [
        ("The Seed Journal", "A worn journal falls from a shelf in the school library, filled with drawings of a garden that no longer exists."),
        ("A Pressed Leaf", "Nia finds a pressed leaf between the pages and notices a date written beside it."),
        ("The Garden Team", "Nia asks Sam and Jo to help discover why the old school garden disappeared."),
        ("A Seed Packet", "A small packet tucked into the journal carries the name of a nearby farming group."),
        ("The Locked Shed", "The friends reach an old shed but do not enter; they ask the caretaker for permission."),
        ("A Soil Sketch", "A sketch shows how rainwater once travelled from the roof to the garden beds."),
        ("The Caretaker's Memory", "The caretaker remembers pupils growing vegetables there many years ago."),
        ("The Missing Instructions", "A torn page hides the notes about preparing the soil."),
        ("A Library Record", "The friends find an old school newsletter describing the garden project."),
        ("A Dry Week", "A hot week makes the new seedlings in another class garden begin to wilt."),
        ("A Better Water Plan", "The group asks their teacher about safely collecting rainwater."),
        ("The Garden Beds", "With adult help, they mark out small beds in a sunny part of the school grounds."),
        ("A Careful Decision", "They reject a plan to use an unknown chemical and ask the agriculture teacher for safe advice."),
        ("The Seed Box", "A labelled box of locally suitable seeds is found in the school store with the caretaker's permission."),
        ("The Old Note", "A note explains which seeds grow well in the local season."),
        ("Choosing Together", "The team compares the seed notes and chooses crops that suit the available space."),
        ("A Visit to the Farmers", "A local grower explains how to space seeds and protect young plants."),
        ("The First Planting", "The children plant a small test row and record each step in a new journal."),
        ("Waiting and Watching", "They observe germination, measure growth and record what changes each week."),
        ("A Small Setback", "Heavy rain washes soil from one bed, so the team improves its simple drainage channel."),
        ("The Garden Open Day", "Families visit the garden and learn how the pupils planned and tested their ideas."),
        ("Sharing the Harvest", "The class shares the vegetables fairly and saves suitable seeds for another planting."),
        ("A Living Classroom", "The school agrees to care for the garden as a shared learning space."),
        ("The Next Journal", "Nia starts a new journal so the next class can build on what they learned."),
    ],
    [
        ("The Missing Market Bell", "The familiar bell that opens the community market is missing on the morning of the traders' fair."),
        ("A Quiet Market", "Without the bell, traders are unsure when the fair activities should begin."),
        ("The Investigation Team", "Amina, Kato and Musa offer to help the market committee look for it."),
        ("A Strange Sound", "Musa remembers hearing a soft metallic sound near the community hall the previous afternoon."),
        ("The First Search", "The friends search public areas with an adult and find a small piece of blue cloth."),
        ("A Responsible Choice", "They decide not to enter closed stalls or private stores without permission."),
        ("The Tailor's Clue", "A tailor recognises the cloth as part of a banner used during the last market celebration."),
        ("The Old Photograph", "A photograph shows the bell beside a noticeboard before the hall was repainted."),
        ("A Missing Record", "The committee's notebook has no entry explaining who last moved the bell."),
        ("The Rainy Afternoon", "Rain interrupts the search, so the friends help protect the committee's paper records."),
        ("A Useful Conversation", "An older trader recalls that the bell was removed during repairs to the hall."),
        ("The Safe Route", "The group asks the caretaker to guide them through the hall's public entrance."),
        ("A Difficult Choice", "A shortcut through a work area is closed, so everyone follows the safe route."),
        ("The Storage Room", "The caretaker opens the approved storage room and shows the group several labelled boxes."),
        ("A Familiar Shape", "A drawing on an inventory sheet matches the missing bell."),
        ("The Real Explanation", "The bell was stored safely while the entrance was repaired, but the record was not updated."),
        ("A Careful Check", "The committee checks the bell and confirms that it is the correct one."),
        ("A Better Record", "Musa suggests adding dates and names whenever shared equipment is moved."),
        ("The Market Plan", "The traders agree on a simple storage and sign-out system for important items."),
        ("Preparing the Fair", "The friends help arrange the public space while adults handle the heavy equipment."),
        ("The Bell Returns", "The market chairperson rings the bell to begin the fair."),
        ("A Thank-You", "Traders thank the team for being patient, respectful and careful."),
        ("A New Noticeboard", "The committee posts a clear equipment record where everyone can see it."),
        ("The Next Fair", "The friends look forward to the next fair, knowing that good records help a community work together."),
    ],
];


def create_chapter_book_plan(
    output: str | Path, title: str = "The Map of Whispering Hill",
    age_band: str = "9-10", pages: int = 24, variation_seed: int = 0,
) -> Path:
    """Create a chapter-by-chapter middle-grade adventure outline and draft prose."""
    if age_band not in {"9-10", "11-13"}:
        raise ValueError("chapter books support age bands 9-10 and 11-13")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 24:
        raise ValueError("chapter books require at least 24 chapters/pages in this profile")
    if pages > len(CHAPTER_BEATS):
        raise ValueError(f"chapter-book draft currently supports at most {len(CHAPTER_BEATS)} distinct chapters")
    if not isinstance(variation_seed, int) or isinstance(variation_seed, bool):
        raise ValueError("variation_seed must be an integer")
    variant_index = variation_seed % len(CHAPTER_BEAT_VARIANTS)
    varied_beats = CHAPTER_BEAT_VARIANTS[variant_index]
    chapters = []
    for index in range(pages):
        heading, paragraph = varied_beats[index % len(varied_beats)]
        if index >= len(CHAPTER_BEATS):
            paragraph = f"The friends reflect on what they learned and find a new detail to investigate. {paragraph}"
        chapters.append({
            "page_id": f"chapter-{index + 1:03d}",
            "chapter_number": index + 1,
            "heading": heading if index < len(CHAPTER_BEATS) else f"{heading}: A New Discovery",
            "text": paragraph,
            "chapter_role": "opening" if index < 3 else "development" if index < pages - 3 else "resolution",
        })
    return _save(
        output, title, "chapter_book", age_band, chapters,
        story_design={"arc": ["setup", "investigation", "setbacks", "discovery", "resolution"],
                      "narrative_variant": ["whispering_hill_map", "school_seed_journal", "missing_market_bell"][variant_index],
                      "draft_notice": "Outline-level chapter prose; expand and edit before publication."},
    )


POEMS = [
    ("Morning Light", "The morning paints the sky with gold,\nA brand-new day begins to unfold.\nThe birds wake up and greet the sun,\nA little hope for everyone."),
    ("The Patient Seed", "A tiny seed beneath the ground,\nWaits for rain without a sound.\nWith light and care it starts to grow,\nA little leaf begins to show."),
    ("My Helpful Hands", "I lend a hand, I share, I care,\nI make a little kindness there.\nA gentle word, a thoughtful deed,\nCan help a friend in time of need."),
    ("The Busy River", "The river travels past the tree,\nIt hums a bright and winding melody.\nIt carries clouds in drops of rain,\nThen finds the open fields again."),
    ("A Book Can Fly", "A book can take me far away,\nTo places near and lands that sway.\nI turn a page, I learn, I see,\nA world of wonder waits for me."),
    ("Count the Stars", "One star shines and then there are two,\nThree little lights in a sky of blue.\nI count them softly, one by one,\nThe night is calm; the day is done."),
    ("Different and Dear", "Some run fast and some walk slow,\nSome like rain and some like snow.\nDifferent ways make friendships strong,\nThere is room for all to belong."),
    ("The Little Bee", "A little bee goes flower to flower,\nWorking gently hour by hour.\nIt helps the garden bloom and grow,\nA busy friend we rarely know."),
    ("A Brave Question", "I do not know, and that is fine,\nA question starts a curious mind.\nI ask, I listen, then I try,\nAnd learn a little more each time."),
    ("The Quiet Moon", "The moon looks down with silver light,\nA gentle lamp across the night.\nThe world grows still, the stars appear,\nTomorrow's dawn is drawing near."),
    ("Clean and Green", "We keep our playground bright and clean,\nWith careful hands and spaces green.\nWe use each bin and do our part,\nTo show the Earth a caring heart."),
    ("The Team", "I may be small, but so are you,\nTogether there is much we can do.\nWe share ideas, we take our turn,\nAnd help each other grow and learn."),
]


def create_poetry_book_plan(
    output: str | Path, title: str = "Little Poems for Bright Days",
    age_band: str = "6-8", pages: int = 12,
    variation_seed: int = 0,
) -> Path:
    """Create original short poems with a theme and read-aloud notes."""
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("poetry books require at least 8 pages")
    if pages > len(POEMS):
        raise ValueError(f"poetry draft currently supports at most {len(POEMS)} distinct poems")
    poems = _varied(POEMS, variation_seed)
    result = []
    for index in range(pages):
        heading, poem = poems[index % len(poems)]
        result.append({
            "page_id": f"poem-{index + 1:03d}",
            "heading": heading,
            "poem": poem,
            "reading_prompt": "Read aloud slowly. Notice the rhythm and the words that rhyme.",
            "illustration_brief": f"An original, child-friendly scene inspired by the poem '{heading}'.",
        })
    return _save(
        output, title, "poetry_rhymes", age_band, result,
        content_note="Original draft poems; check rhythm, vocabulary and age suitability before publication.",
    )


READING_PASSAGES = [
    ("The School Garden",
     "Every Friday, Amina and her classmates visit the small garden behind their classroom. They loosen the soil, remove weeds and water the young plants. Amina enjoys watching the bean vines climb their wooden supports. Their teacher reminds them to take only what is ready and to leave flowers for visiting insects.",
     [("Where is the garden?", "Behind the classroom."), ("What do the bean vines climb?", "Wooden supports."), ("Why should the children leave some flowers?", "So visiting insects can use them.")]),
    ("A Market Morning",
     "On Saturday, Kato walks to the market with his aunt. They carry a basket and make a short list before leaving home. At the fruit stall, Kato helps choose ripe mangoes and oranges. His aunt checks the prices, pays the seller and thanks him. They return home before the afternoon rain.",
     [("Who goes to the market with Kato?", "His aunt."), ("Name one fruit they buy.", "Mangoes or oranges."), ("Why do they return before the rain?", "To get home before the afternoon rain.")]),
    ("The Weaver Bird",
     "A weaver bird chooses a strong branch above the garden path. It gathers long grass and carefully weaves a hanging nest. The nest sways when the wind blows, but its entrance points downwards. The bird keeps working until the nest is ready. The children watch quietly from a distance so they do not disturb it.",
     [("What does the bird use to build its nest?", "Long grass."), ("Where is the nest?", "On a strong branch above the garden path."), ("Why do the children watch from a distance?", "So they do not disturb the bird.")]),
    ("The Library Book",
     "Musa borrows a book about the planets from the school library. He reads one chapter each evening and writes new words on small cards. When he finishes, he tells his sister why the Moon seems to change shape. She asks to borrow the book next. Musa returns it on time so another pupil can enjoy it.",
     [("What is Musa's book about?", "The planets."), ("How does he remember new words?", "He writes them on small cards."), ("Why does Musa return the book on time?", "So another pupil can borrow it.")]),
    ("A Rainy Walk",
     "Dark clouds gather while Naki walks home from school. She puts her exercise books inside her bag and waits under the school shelter. A teacher advises the pupils not to run across the wet road. When the rain becomes lighter, Naki walks with her neighbour along the safe footpath.",
     [("Where does Naki wait?", "Under the school shelter."), ("What does she protect from the rain?", "Her exercise books."), ("Why should pupils avoid running across a wet road?", "It can be slippery and unsafe.")]),
    ("Keeping the Stream Clean",
     "The stream near the village is home to small fish and water insects. One morning, children notice plastic wrappers beside the bank. They tell an adult, who brings gloves and a safe collection bag. Together they remove the litter and place it in a proper bin. They learn that clean water helps people, plants and animals.",
     [("Name one living thing in the stream.", "Small fish or water insects."), ("Who brings gloves and a collection bag?", "An adult."), ("How does clean water help the area?", "It supports people, plants and animals.")]),
    ("The Team's Plan",
     "The school team has one week to prepare for a friendly sports day. Each pupil chooses a useful job. Some check the equipment, others mark the playing area, and two pupils prepare drinking water. When a classmate becomes worried, the captain listens and helps the group make a new plan.",
     [("How long does the team have to prepare?", "One week."), ("Name one job the pupils do.", "Check equipment, mark the area or prepare drinking water."), ("What does the captain do when a classmate is worried?", "Listens and helps make a new plan.")]),
    ("The Lost Puppy",
     "During an afternoon walk, Joel hears a soft sound near a shop. A small puppy is sitting beside the doorway. Joel does not try to carry it away. He tells the shopkeeper and asks a nearby adult for help. Soon, the owner arrives and recognises the puppy's red collar.",
     [("Where does Joel hear the sound?", "Near a shop."), ("What colour is the puppy's collar?", "Red."), ("Why does Joel ask an adult for help?", "To keep the puppy and himself safe and find its owner.")]),
]


READING_TOPIC_BANKS = {
    "wildlife_reading": [
        ("The Elephant Family", "An elephant herd moves together through a woodland. The older elephants help guide the younger ones towards food and water. The herd pauses in a shady place during the hottest part of the day. The young elephants stay close to the adults.", [("What guides the younger elephants?", "The older elephants."), ("Where does the herd pause?", "In a shady place."), ("Why do the young elephants stay close?", "The adults help guide and protect them.")]),
        ("A Weaver Bird's Nest", "A weaver bird carries strips of grass to a branch. It weaves the strips together to make a hanging nest. The entrance is shaped carefully. A child watches from far away and leaves the bird undisturbed.", [("What does the bird carry?", "Strips of grass."), ("Where does it build the nest?", "On a branch."), ("Why does the child watch from far away?", "To leave the bird undisturbed.")]),
        ("The Frog's Life", "A frog lays eggs in water. The eggs hatch into tadpoles, which have tails and live in water. As they grow, they develop legs and change into young frogs. The life cycle shows how an animal can change as it grows.", [("Where are the eggs laid?", "In water."), ("What do tadpoles have?", "Tails."), ("What happens as tadpoles grow?", "They develop legs and change into young frogs.")]),
        ("Watching Giraffes", "At a wildlife reserve, a guide asks visitors to remain inside the viewing area. A giraffe reaches leaves high in a tree. The group watches quietly and uses binoculars. No one tries to feed or touch the animal.", [("Where are the visitors?", "At a wildlife reserve."), ("What does the giraffe reach for?", "Leaves high in a tree."), ("Why do visitors stay in the viewing area?", "To watch safely without disturbing the giraffe.")]),
        ("The Busy Termites", "Termites live in colonies and build mounds in some habitats. They feed on plant material. As they break down dead plants, they help return materials to the soil. Other animals may use old termite mounds for shelter.", [("Where do termites live?", "In colonies."), ("What do they feed on?", "Plant material."), ("How can termites help the habitat?", "They break down dead plants and return materials to the soil.")]),
        ("A Bird at the Water's Edge", "A heron stands still beside shallow water. It watches carefully before catching a small fish. When people walk too close, the bird flies to a quieter part of the wetland. The visitors move back and continue watching from a distance.", [("Where does the heron stand?", "Beside shallow water."), ("What does it catch?", "A small fish."), ("Why do visitors move back?", "To give the bird space and avoid disturbing it.")]),
        ("Bees and Flowers", "A bee visits a flower to collect nectar. Pollen sticks to its body and may be carried to another flower. This movement of pollen is called pollination. Many plants depend on pollination to make seeds or fruit.", [("What does the bee collect?", "Nectar."), ("What sticks to the bee's body?", "Pollen."), ("What is the movement of pollen called?", "Pollination.")]),
        ("Protecting a Habitat", "A wetland provides food and shelter for many living things. People in a nearby community agree not to dump rubbish into the water. They explain that clean habitats help birds, fish, plants and people. The community plans regular safe clean-ups with adult leaders.", [("What does a wetland provide?", "Food and shelter."), ("What do people agree not to do?", "Dump rubbish into the water."), ("Who leads the clean-ups?", "Adults in the community.")]),
    ],
    "community_reading": [
        ("A Helpful Market", "At the market, Asha helps her grandmother compare the prices of tomatoes. They check that the vegetables are fresh and buy only what they need. Asha carries the light basket while her grandmother pays the seller. They thank the seller before leaving.", [("Who visits the market with Asha?", "Her grandmother."), ("What do they compare?", "The prices of tomatoes."), ("Why do they buy only what they need?", "To plan their shopping carefully.")]),
        ("The New Pupil", "A new pupil joins Daniel's class. During break, Daniel notices that the pupil is standing alone. He introduces himself and asks whether the pupil would like to join a ball game. The new pupil smiles and joins the group.", [("Who joins the class?", "A new pupil."), ("What does Daniel invite the pupil to do?", "Join a ball game."), ("How does the new pupil respond?", "The pupil smiles and joins the group.")]),
        ("A Shared Garden", "Families in one neighbourhood care for a shared garden. Each family takes turns watering the vegetables and removing weeds. The children place fallen leaves in a compost container with adult help. Everyone shares the harvest fairly.", [("Who cares for the garden?", "Families in the neighbourhood."), ("What do children put in the compost container?", "Fallen leaves."), ("How is the harvest shared?", "Fairly among everyone.")]),
        ("The Library Helpers", "Two pupils help arrange returned books in the school library. They read the labels and place each book on the correct shelf. When they find a torn page, they show the librarian instead of trying to repair it themselves.", [("Where do the pupils help?", "In the school library."), ("How do they know where books belong?", "They read the labels."), ("What do they do when they find a torn page?", "They show the librarian.")]),
        ("Planning a Sports Day", "The class plans a sports day. One group checks the equipment, another prepares drinking water, and a third welcomes visitors. When rain begins, the teacher helps everyone move to a safe indoor activity.", [("What event is the class planning?", "A sports day."), ("Who prepares drinking water?", "One of the groups."), ("Who helps the class change plans when it rains?", "The teacher.")]),
        ("A Thank-you Note", "Mariam's neighbour helps carry a heavy box to the community hall. Mariam writes a short thank-you note with her family. The neighbour feels appreciated and offers to help at the next community event.", [("Who helps carry the box?", "Mariam's neighbour."), ("Where is the box taken?", "To the community hall."), ("How does Mariam show gratitude?", "She writes a thank-you note.")]),
        ("Keeping the Path Clear", "After a community meeting, residents notice that a footpath is blocked by fallen branches. They do not try to move the heavy branches alone. They inform the local adults, who arrange safe help to clear the path.", [("What blocks the footpath?", "Fallen branches."), ("Do residents move the heavy branches alone?", "No."), ("What do they do instead?", "They inform local adults who arrange safe help.")]),
        ("A Fair Team", "Four friends are preparing a class display. They agree on the jobs before they begin. One gathers books, another sorts pictures, and the others arrange the display. They check the work together and make sure everyone has contributed.", [("How many friends are preparing the display?", "Four."), ("What do they agree on first?", "The jobs."), ("How do they make sure the work is fair?", "Everyone has a task and they check the work together.")]),
    ],
    "science_reading": [
        ("Why Shadows Change", "A tree blocks some of the sunlight and makes a shadow on the ground. In the morning, the shadow may point in a different direction from the afternoon. The Sun appears to move across the sky because Earth rotates. We should never look directly at the Sun.", [("What makes the tree's shadow?", "The tree blocks some sunlight."), ("Why can the shadow point in a different direction later?", "The Sun appears in a different position as Earth rotates."), ("What safety rule is given?", "Never look directly at the Sun.")]),
        ("A Paper Bridge", "A class places a flat strip of paper between two stable supports. The paper bends when large counters are added. The teacher folds another strip into a stronger shape. The class compares the two bridges using the same number of counters.", [("What supports the paper bridge?", "Two stable supports."), ("What happens to the flat paper?", "It bends when counters are added."), ("Why does the class use the same number of counters?", "To make a fair comparison.")]),
        ("Water in Three States", "Water can be a solid, a liquid or a gas. Ice is solid water. Water in a cup is liquid. Water vapour is water in gas form and is usually invisible. Heating and cooling can change water from one state to another.", [("What state is ice?", "Solid."), ("What state is water in a cup?", "Liquid."), ("What can change water from one state to another?", "Heating and cooling.")]),
        ("Testing Absorbency", "A learner places equal drops of clean water on a piece of cloth and a piece of plastic. The cloth absorbs the water, while the drops remain on the plastic surface. The learner records the result and repeats the test to check it.", [("What two materials are tested?", "Cloth and plastic."), ("Which material absorbs the water?", "The cloth."), ("Why is the test repeated?", "To check the result.")]),
        ("The Moving Magnet", "A magnet attracts some objects made from iron or steel. It does not attract every material. The class tests large safe objects and records which ones move towards the magnet. They keep magnets away from mouths and electronic devices.", [("What materials can a magnet attract?", "Some objects made from iron or steel."), ("Does it attract every material?", "No."), ("Name one safety rule.", "Keep magnets away from mouths and electronic devices.")]),
        ("Growing a Bean", "A bean seed placed on damp cotton begins to change after several days. A small root appears first, followed by a shoot. The learner keeps the cotton damp but not flooded and observes the seed each day with an adult.", [("Where is the bean seed placed?", "On damp cotton."), ("What appears first?", "A small root."), ("How should the cotton be kept?", "Damp but not flooded.")]),
        ("Sound Vibrations", "When a ruler is gently plucked at the edge of a stable table, it vibrates and makes a sound. A shorter loose section may make a different pitch from a longer section. The learner listens carefully and keeps the ruler pointed away from others.", [("What happens when the ruler is plucked?", "It vibrates and makes a sound."), ("What may change the pitch?", "The length of the loose section."), ("How should the ruler be held?", "Pointed away from others.")]),
        ("Filtering Demonstration", "An adult pours muddy demonstration water through layers of clean gravel and sand. The water looks clearer after passing through the layers. The class learns that this does not make the water safe to drink because harmful germs may remain.", [("Who pours the water?", "An adult."), ("What materials are in the filter?", "Clean gravel and sand."), ("Is the filtered water safe to drink?", "No; harmful germs may remain.")]),
    ],
}


def create_reading_comprehension_plan(
    output: str | Path, title: str = "Read, Think and Understand",
    age_band: str = "6-8", pages: int = 8,
    variation_seed: int = 0,
    topic_lens: str | None = None,
) -> Path:
    """Create topic-focused original reading passages with a matched answer guide."""
    if age_band not in {"6-8", "9-10"}:
        raise ValueError("reading-comprehension drafts currently support age bands 6-8 and 9-10")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("reading-comprehension books require at least 8 pages")
    if topic_lens is not None:
        if topic_lens not in READING_TOPIC_BANKS:
            raise ValueError(f"Unsupported reading topic lens: {topic_lens}")
        source_passages = READING_TOPIC_BANKS[topic_lens]
    else:
        source_passages = READING_PASSAGES
    if pages > len(source_passages):
        raise ValueError(f"reading-comprehension draft currently supports at most {len(source_passages)} distinct passages for this lens")
    passages = _varied(source_passages, variation_seed)
    pages_data, answer_pages = [], []
    for index in range(pages):
        heading, passage, questions = passages[index]
        page_questions, page_answers = [], []
        for question_index, (prompt, answer) in enumerate(questions, start=1):
            question_id = f"reading-{index + 1:03d}-{question_index:02d}"
            page_questions.append({"question_id": question_id, "prompt": prompt})
            page_answers.append({"question_id": question_id, "answer": answer})
        pages_data.append({
            "page_id": f"page-{index + 1:03d}",
            "heading": heading,
            "passage": passage,
            "section": "Read the passage, then answer the questions.",
            "instruction": "Read carefully. Answer each question using information from the passage.",
            "questions": page_questions,
        })
        answer_pages.append({"page_id": f"answer-{index + 1:03d}", "answers": page_answers})
    return _save(
        output, title, "educational", age_band, pages_data,
        subject="literacy",
        topic="reading_comprehension",
        companion_edition={"type": "answer_key", "title": f"{title} — Answer Guide",
                           "pages": answer_pages},
        learning_design={"skills": ["literal comprehension", "inference", "vocabulary"],
                         "answer_key_complete": True},
    )


LIFE_SKILLS = [
    ("Asking for Help", "You cannot understand an instruction at school.", ["Pretend you understand", "Ask the teacher politely", "Leave the task unfinished"], 1, "A trusted adult can explain the instruction."),
    ("Taking Turns", "Two friends want to use the same game at once.", ["Take turns", "Grab the game", "Stop speaking to each other"], 0, "Agreeing on turns helps everyone participate."),
    ("Online Safety", "A stranger online asks for your home address.", ["Send the address", "Keep it private and tell a trusted adult", "Ask the stranger for theirs"], 1, "Keep personal information private and involve a trusted adult."),
    ("Managing Feelings", "You feel angry after losing a game.", ["Take a breath and talk calmly", "Break something", "Blame another player"], 0, "Pause, breathe and choose a safe response."),
    ("Healthy Routines", "You are preparing for a school day.", ["Skip breakfast and rush", "Prepare what you need and get enough rest", "Stay up all night"], 1, "Planning and rest can make the morning easier."),
    ("Respecting Differences", "A new pupil speaks or learns differently.", ["Leave them out", "Listen and include them", "Make fun of them"], 1, "Respect and inclusion help people feel welcome."),
    ("Solving Problems", "Your group cannot agree on a project idea.", ["Listen to each idea and compare them", "Shout until others agree", "Give up immediately"], 0, "Listening helps a group find a fair solution."),
    ("Caring for Shared Places", "You see litter in a playground.", ["Ignore it every time", "Tell an adult and use a bin safely", "Throw more litter"], 1, "Keep shared spaces clean and ask for help when needed."),
]


LIFE_SKILLS_TOPIC_BANKS = {
    "safe_choices": [
        ("Crossing Safely", "You need to cross a busy road near school.", ["Run between parked cars", "Use a safe crossing with a trusted adult", "Follow another child without looking"], 1, "A trusted adult and a safe crossing help you cross carefully."),
        ("Online Privacy", "A person you do not know asks for your password.", ["Share it to be friendly", "Keep it private and tell a trusted adult", "Post it publicly"], 1, "Passwords and private information must be protected."),
        ("Uncomfortable Secret", "Someone asks you to keep a secret that makes you feel unsafe.", ["Keep quiet forever", "Tell a trusted adult you trust", "Agree to meet them alone"], 1, "Children can tell a trusted adult about anything that makes them feel unsafe."),
        ("Getting Lost", "You cannot see your group in a busy public place.", ["Leave the place alone", "Stay in a safe public spot and ask an appropriate worker for help", "Go with a stranger who offers a ride"], 1, "Stay visible in a safe place and seek help from an appropriate trusted adult."),
        ("Unknown Substances", "You find a bottle with an unknown liquid.", ["Taste it", "Smell it closely", "Do not touch it and tell an adult"], 2, "Unknown substances can be harmful; an adult should handle them."),
        ("Fire Safety", "You notice smoke coming from a room.", ["Hide inside", "Move away and alert an adult immediately", "Try to investigate alone"], 1, "Move to safety and alert an adult; never investigate a fire alone."),
        ("Safe Boundaries", "Someone asks you to go somewhere alone and you feel unsure.", ["Go without telling anyone", "Say no and tell a trusted adult", "Keep it secret"], 1, "You can say no and seek help when a situation feels unsafe."),
        ("Asking for Help", "You do not understand an instruction from an adult.", ["Pretend you understand", "Ask politely for help", "Leave without telling anyone"], 1, "Asking a trusted adult for clarification is a safe choice."),
    ],
    "money_habits": [
        ("Needs and Wants", "You have money for one item and need a school exercise book.", ["Buy a toy first", "Choose the needed exercise book", "Spend it all on sweets"], 1, "Needs should be considered before wants."),
        ("Saving a Goal", "You want to save for a school bag.", ["Set a goal and save a little regularly", "Spend every coin immediately", "Borrow without a plan"], 0, "A clear goal and regular saving can help you plan."),
        ("Comparing Prices", "Two shops sell the same size notebook at different prices.", ["Compare the prices and quality", "Choose without checking", "Buy both even if you need one"], 0, "Comparing price and quality helps make informed choices."),
        ("Keeping Money Safe", "You receive money for a planned purchase.", ["Leave it where anyone can take it", "Keep it in a safe place", "Show it to strangers"], 1, "Keep money secure and involve a trusted adult."),
        ("Planning Spending", "You have a small amount to use during the week.", ["Plan what is needed first", "Spend it all on the first day", "Buy things because friends do"], 0, "Planning helps money last for important needs."),
        ("Giving and Sharing", "A classmate has forgotten a pencil.", ["Offer to share if you have an extra", "Demand payment before helping", "Make fun of them"], 0, "Kindness can include sharing when it is safe and practical."),
        ("Recognising Scams", "A message promises a prize if you send money or private details.", ["Send the details quickly", "Ignore it and tell a trusted adult", "Forward it to everyone"], 1, "Unexpected prize requests can be scams; ask a trusted adult."),
        ("Simple Records", "You want to know where your pocket money went.", ["Keep a simple list of spending", "Guess and forget", "Hide every purchase"], 0, "A simple record helps you understand spending."),
    ],
    "caring_community": [
        ("Welcoming Someone", "A new child joins your class and sits alone.", ["Invite them to join an activity", "Laugh at them", "Tell others to avoid them"], 0, "A friendly welcome helps people feel included."),
        ("Listening Well", "A friend is explaining why they feel upset.", ["Interrupt and change the topic", "Listen and let them finish", "Share their story publicly"], 1, "Listening respectfully shows care."),
        ("Sharing Tasks", "Your group must tidy a shared space.", ["Agree on fair tasks together", "Leave everything to one person", "Hide the supplies"], 0, "Sharing tasks helps a group work fairly."),
        ("Helping Safely", "You see a younger child struggling with a heavy object.", ["Lift it alone even if unsafe", "Ask an adult to help", "Ignore the child"], 1, "An adult can help make the situation safe."),
        ("Respecting Differences", "A classmate communicates differently from you.", ["Be patient and include them", "Copy them to make others laugh", "Refuse to work together"], 0, "People communicate in different ways and deserve respect."),
        ("Caring for Nature", "You see litter in a shared playground.", ["Tell an adult and use a bin safely", "Throw more litter", "Touch unknown sharp waste"], 0, "Keep shared places clean but avoid dangerous waste."),
        ("Resolving Disagreement", "Your group has two different ideas.", ["Listen and compare both ideas", "Shout until one person gives in", "Stop cooperating"], 0, "Listening and fair discussion help solve disagreements."),
        ("Community Gratitude", "Someone helps your group complete a task.", ["Say thank you", "Ignore their effort", "Claim all the credit"], 0, "Showing gratitude recognises other people's contributions."),
    ],
}


def create_life_skills_plan(
    output: str | Path, title: str = "Everyday Choices: Life Skills for Kids",
    age_band: str = "6-8", pages: int = 8,
    variation_seed: int = 0,
    topic_lens: str | None = None,
) -> Path:
    """Create topic-focused scenario-based life-skills lessons with answer guidance."""
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("life-skills books require at least 8 pages")
    if topic_lens is not None:
        if topic_lens not in LIFE_SKILLS_TOPIC_BANKS:
            raise ValueError(f"Unsupported life-skills topic lens: {topic_lens}")
        source_skills = LIFE_SKILLS_TOPIC_BANKS[topic_lens]
    else:
        source_skills = LIFE_SKILLS
    if pages > len(source_skills):
        raise ValueError(f"life-skills draft currently supports at most {len(source_skills)} distinct scenarios for this lens")
    skills = _varied(source_skills, variation_seed)
    pages_data, answer_pages = [], []
    for index in range(pages):
        skill, scenario, options, answer_index, explanation = skills[index % len(skills)]
        question_id = f"choice-{index + 1:03d}"
        pages_data.append({
            "page_id": f"page-{index + 1:03d}",
            "heading": skill,
            "scenario": scenario,
            "instruction": "Choose the safest and kindest response.",
            "options": options,
            "question_id": question_id,
            "child_action": "circle_or_select_one_answer",
        })
        answer_pages.append({
            "page_id": f"answer-{index + 1:03d}",
            "answers": [{"question_id": question_id, "answer": options[answer_index],
                         "explanation": explanation}],
        })
    return _save(
        output, title, "life_skills", age_band, pages_data,
        companion_edition={"type": "solutions", "title": f"{title} — Grown-up Guide",
                           "pages": answer_pages},
        learning_design={"scenario_based": True, "answer_key_complete": True,
                         "no_free_drawing_tasks": True},
    )


ACTIVITY_SETS = [
    ("Observation", "Look at the supplied picture and circle the three objects that belong outdoors.", ["tree", "cloud", "bird", "toaster", "shoe"], ["tree", "cloud", "bird"]),
    ("Sorting", "Circle the two animals.", ["goat", "spoon", "fish", "chair"], ["goat", "fish"]),
    ("Sequence", "Choose what comes next: morning, afternoon, ...", ["evening", "yesterday", "breakfast"], ["evening"]),
    ("Matching", "Match each item to its use by selecting the correct pair.", ["cup — drinking", "pillow — writing", "shoe — walking"], ["cup — drinking", "shoe — walking"]),
    ("Counting", "Count the four objects shown in the supplied illustration and select the number.", ["3", "4", "5"], ["4"]),
    ("Healthy choices", "Circle the two habits that help keep us healthy.", ["wash hands", "sleep well", "skip all meals", "never drink water"], ["wash hands", "sleep well"]),
    ("Word knowledge", "Choose the word that means the opposite of 'hot'.", ["cold", "bright", "wide"], ["cold"]),
    ("Patterns", "What comes next: circle, square, circle, square, ...?", ["triangle", "circle", "star"], ["circle"]),
    ("Road awareness", "Choose the safest place to cross a road.", ["at a safe crossing with an adult", "between parked cars", "anywhere while running"], ["at a safe crossing with an adult"]),
    ("Nature", "Which two things help most plants grow?", ["water", "light", "plastic toys", "coins"], ["water", "light"]),
    ("Time", "Which activity usually happens before bedtime?", ["getting ready to sleep", "starting the school day", "eating breakfast"], ["getting ready to sleep"]),
    ("Kindness", "Choose a helpful response when a friend feels sad.", ["listen and offer support", "laugh at them", "ignore them"], ["listen and offer support"]),
]


def create_activity_book_plan(
    output: str | Path, title: str = "Think, Choose and Explore",
    age_band: str = "6-8", pages: int = 12,
    variation_seed: int = 0,
) -> Path:
    """Create varied selection-based activities with a matched answer guide."""
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 12:
        raise ValueError("activity books require at least 12 pages")
    if pages > len(ACTIVITY_SETS):
        raise ValueError(f"activity-book draft currently supports at most {len(ACTIVITY_SETS)} distinct activities")
    activities = _varied(ACTIVITY_SETS, variation_seed)
    pages_data, answer_pages = [], []
    for index in range(pages):
        heading, instruction, options, answers = activities[index % len(activities)]
        question_id = f"activity-{index + 1:03d}"
        pages_data.append({
            "page_id": f"page-{index + 1:03d}",
            "heading": heading,
            "instruction": instruction,
            "options": options,
            "question_id": question_id,
            "child_action": "circle_match_count_or_select",
        })
        answer_pages.append({
            "page_id": f"answer-{index + 1:03d}",
            "answers": [{"question_id": question_id, "answers": answers}],
        })
    return _save(
        output, title, "activity", age_band, pages_data,
        companion_edition={"type": "answer_key", "title": f"{title} — Answer Guide",
                           "pages": answer_pages},
        interaction_policy="Use supplied pictures and circle, match, count or select. Never ask for freehand drawing.",
    )
