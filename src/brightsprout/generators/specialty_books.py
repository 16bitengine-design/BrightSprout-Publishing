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


STEM_TOPIC_BANKS = {
    "safe_observations": [
        ("Leaf comparison", "fallen leaves of different sizes", "a clean tray and adult supervision", "Compare the shapes, textures and sizes of fallen leaves without picking from protected plants.", "Do not taste plants. Avoid unknown or irritating species and wash hands afterwards.", "Which features are shared and which are different?"),
        ("Cloud watching", "a safe outdoor viewing place", "an adult and a short observation period", "Observe cloud shapes and whether they move or change during a short period.", "Never look at the Sun. Go indoors if thunder or lightning occurs.", "What changed? What stayed similar?"),
        ("Puddle evaporation", "a small shallow puddle in a safe area", "time and adult guidance", "Observe how a small puddle changes as the weather changes; do not touch or drink the water.", "Keep away from roads, drains and stagnant water.", "What conditions might affect how quickly water disappears?"),
        ("Seed sorting", "large, familiar seeds supplied by an adult", "separate labelled containers", "Sort seeds by visible features such as size, shape or colour without tasting them.", "Use only large safe seeds; keep away from mouths and wash hands.", "Which sorting rule did you use?"),
        ("Bird observation", "birds visible from a distance", "a quiet observation point", "Watch birds from a distance and note how they move or where they perch.", "Do not approach nests, feed wild birds or handle animals.", "What behaviours did you observe?"),
        ("Shadow tracking", "a stationary object in an open safe area", "chalk-free observation card and adult", "Compare the object's shadow at two different times without looking at the Sun.", "Never look directly at the Sun; avoid hot surfaces.", "How did the shadow's direction or length change?"),
        ("Sound map", "everyday sounds in a calm room", "a listening checklist", "Listen quietly and classify sounds as near or far, loud or soft.", "Keep volume comfortable and never place objects in ears.", "Which sounds were easiest to locate?"),
        ("Water absorption", "small pieces of clean paper and cloth", "a few drops of clean water", "With adult help, compare how equal drops spread or soak into clean materials.", "Wipe spills and keep water away from electrical devices.", "Which material absorbed water most quickly?"),
    ],
    "simple_machines": [
        ("Lever model", "a sturdy ruler and a large soft block", "a stable low table", "With an adult, place the ruler over the block and gently compare lifting a light object at different positions.", "Use only light objects; keep fingers clear of pinch points.", "How does moving the support change the effort?"),
        ("Wheel and axle", "a toy with wheels", "a smooth clear floor", "Observe how wheels help a toy move across a clear surface.", "Keep the path clear and do not use toys near stairs.", "How does rolling differ from sliding?"),
        ("Pulley observation", "a safe, pre-assembled classroom pulley model", "adult supervision and a very light load", "Watch an adult use a classroom pulley to raise a light object slowly.", "Children do not climb, suspend themselves or build overhead rigs.", "What changes when the rope is pulled?"),
        ("Inclined plane", "a sturdy board and a soft toy", "a low stable support", "With an adult, compare moving a soft toy up a gentle slope and lifting it straight up.", "Use a low slope; secure supports and keep the floor clear.", "Which route needs a gentler push?"),
        ("Screw threads", "a large plastic screw-top container", "adult supervision", "Open and close a clean plastic screw-top container and observe the spiral thread.", "Use large containers only; no sharp metal tools.", "How does turning move the lid?"),
        ("Wedge examples", "safe pictures of a doorstop and a blunt splitting wedge", "picture cards", "Compare pictures of wedges and discuss how their sloping surfaces help separate or hold objects.", "Use pictures only; do not handle sharp tools.", "What do the examples have in common?"),
        ("Gears", "a large enclosed gear toy", "a flat stable surface", "Turn one exposed safe toy control and observe how connected gears move.", "Use enclosed child-safe toys; keep fingers away from moving parts.", "Which way does the connected gear turn?"),
        ("Design improvement", "a pre-made paper bridge model", "paper and large counters with adult supervision", "Test a pre-made paper bridge, then compare it with a safely folded version prepared by an adult.", "Use a low stable setup and large counters; no climbing or heavy loads.", "What changed in the bridge's performance?"),
    ],
    "water_engineering": [
        ("Rainwater route", "a shallow tray and a small amount of clean water", "a tilted tray prepared by an adult", "Observe how water moves down a gently tilted tray and compare two safe routes.", "Use very little water, wipe spills and keep away from electrical items.", "Which route carried water most directly?"),
        ("Soil and water", "two small trays of clean soil", "a small watering cup", "With an adult, gently pour equal small amounts of water onto bare soil and soil covered with clean mulch.", "Do not use unknown soil; wash hands and avoid runoff near drains.", "Which tray showed more surface movement?"),
        ("Drip irrigation model", "a pre-made large-hole drip bottle prepared by an adult", "a plant pot and tray", "Observe how a pre-made drip model releases small amounts of water near a plant pot.", "Adult prepares all materials; no cutting tools; use clean water.", "How could slow delivery reduce waste?"),
        ("Water storage", "clean covered containers of different shapes", "measuring cup and adult", "Compare how much clean water different safe containers can hold using a measuring cup.", "Use clean containers only; never drink demonstration water.", "Which container held the greatest measured amount?"),
        ("Filter layers", "clean gravel, sand and cloth", "a wide funnel and collection cup", "With an adult, observe how a model filter changes the appearance of muddy demonstration water.", "Never drink filtered water; adult handles setup and cleanup.", "Why is clear-looking water not automatically safe?"),
        ("Catchment model", "a sloped tray and a small cup", "a little clean water", "Pour a small amount of water onto a model roof and observe where it collects.", "Use a low stable surface and wipe spills promptly.", "How could a gutter guide water into storage?"),
        ("Leak detection", "a clean container with a pre-made small leak", "a tray and adult supervision", "Observe a prepared container and identify where drops escape; an adult repairs it.", "Adult prepares the model; do not use glass or sharp tools.", "Why should leaks be repaired quickly?"),
        ("Water use audit", "picture cards showing everyday water uses", "sorting cards", "Sort picture cards into essential uses and ways to avoid wasting water.", "Discuss safe water only; do not handle unknown water sources.", "Which small action could save water each day?"),
    ],
}


def create_stem_plan(
    output: str | Path, title: str = "Curious Minds: Safe STEM Explorations",
    age_band: str = "6-8", pages: int = 8,
    variation_seed: int = 0,
    topic_lens: str | None = None,
) -> Path:
    """Create topic-focused adult-supervised STEM plans with explicit safety notes."""
    if age_band not in {"6-8", "9-10", "11-13"}:
        raise ValueError("STEM exploration supports age bands 6-8, 9-10 and 11-13")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("STEM books require at least 8 pages")
    if topic_lens is not None:
        if topic_lens not in STEM_TOPIC_BANKS:
            raise ValueError(f"Unsupported STEM topic lens: {topic_lens}")
        source_activities = STEM_TOPIC_BANKS[topic_lens]
    else:
        source_activities = STEM_ACTIVITIES
    if pages > len(source_activities):
        raise ValueError(f"STEM draft currently supports at most {len(source_activities)} distinct activities for this lens")
    activities = _varied(source_activities, variation_seed)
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


BRIGHTPATH_HEROES = [
    {"name":"Amani","species":"human","hero_name":"Wayfinder","role":"team navigator","age":11,"personality":"thoughtful and brave; sometimes plans for too long","voice":"clear, measured and organised; explains routes, sequence and what the evidence lets the team conclude","speech_habit":"uses precise direction words and calm check-ins, without sounding like a grown-up lecturer","visual_identity":"deep brown skin, short coiled hair, teal-and-coral field jacket, cream map-sash and round compass badge on left shoulder","hero_skill":"map reading, route planning and noticing landmarks","signature_tool":"fold-out community map and child-safe compass","limitation":"maps cannot replace checking current conditions or asking local adults"},
    {"name":"Nia","species":"human","hero_name":"Rainwhistle","role":"water and nature problem-solver","age":10,"personality":"patient, observant and caring; sometimes worries about every possibility","voice":"gentle, attentive and reassuring; notices small changes in water, weather and living things","speech_habit":"asks careful observation questions and checks that everyone is safe","visual_identity":"dark skin, two puff buns with yellow clips, blue-and-sunflower waterproof vest, raindrop emblem and bright yellow gumboots","hero_skill":"observing water flow, plants and weather clues","signature_tool":"small rain gauge and labelled observation notebook","limitation":"never enters drains, floodwater or unsafe riverbanks; calls an adult"},
    {"name":"Kito","species":"human","hero_name":"Soundtrail","role":"pattern spotter and careful listener","age":9,"personality":"curious, funny and considerate; sometimes hesitates to speak up","voice":"curious, lively and lightly playful; turns sounds and patterns into questions that can be checked","speech_habit":"often starts with what he noticed, then asks what it might mean instead of claiming certainty","visual_identity":"warm brown skin, close-cropped hair, orange hoodie under navy utility vest, turquoise ear-shaped badge and striped trainers","hero_skill":"listening for patterns and asking clear questions","signature_tool":"simple pocket sound meter used only in safe places","limitation":"sound clues can mislead; checks evidence rather than guessing"},
    {"name":"Zuri","species":"human","hero_name":"Gearleaf","role":"inventor and practical builder","age":11,"personality":"inventive, energetic and generous; sometimes rushes before testing","voice":"energetic, practical and collaborative; thinks aloud about testing, adjusting and making useful things","speech_habit":"uses hands-on verbs and invites others to check a model before trusting it","visual_identity":"deep umber skin, shoulder-length twists, leaf-green jacket with copper fasteners, violet tool belt and gear-and-leaf badge","hero_skill":"designing, testing and improving simple solutions","signature_tool":"compact kit of large safe connectors, measuring tape and reusable parts","limitation":"adults handle sharp tools, electricity, heights and hazardous repairs"},
]

BRIGHTPATH_STORY_ARCS = {
"garden_mystery": [
("The Wilted Row","Nia","The bean leaves are drooping, but the soil is wet.","Nia compares two garden rows without pulling any plants.","Amani","Let's gather clues before we choose a fix.","Amani marks the two rows on the community garden map.","Observe before acting"),
("A Sound Beneath the Leaves","Kito","I hear a faint trickle near the far path.","Kito listens from the clear path and notes the sound.","Zuri","I'll model the water route instead of digging.","Zuri lays out a tabletop pipe model with large connectors.","Evidence before guesses"),
("The Map Clue","Amani","The water line should pass beside the second bed.","Amani checks the garden plan against visible markers.","Nia","The wet soil is only on one side.","Nia points to the boundary between wet and dry soil.","Compare evidence"),
("A Safe Check","Zuri","The model shows where a connector might have slipped.","Zuri tests the model with adult garden coordinator Ms Asha.","Kito","The trickle gets louder near the storage tank.","Kito records the sound from the safe path as Ms Asha checks the tank.","Ask adults to check hazards"),
("The Hidden Leak","Nia","There is a small leak at the tank outlet.","Ms Asha points out a loose fitting while the children stand back.","Amani","Now we know why one row got too much water.","Amani updates the map with the confirmed cause.","Use confirmed facts"),
("A Better Plan","Zuri","We can label the watering zones after the repair.","Zuri makes waterproof labels while the adult repairs the fitting.","Nia","And check the soil before watering again.","Nia adds a soil-check reminder to the garden board.","Design a practical solution"),
("The Garden Recovers","Kito","The trickle has stopped. The rows are getting the right amount.","The team observes the repaired system over the next few days.","Zuri","Testing the fix matters as much as finding it.","Zuri ticks off the repair check with Ms Asha.","Test and monitor"),
("The Brightpath Promise","Amani","A good hero does not guess. A good hero helps the team find out.","The four friends stand beside the healthy garden with distinct badges visible.","All four","Brightpath Crew: clues first, teamwork always!","The team celebrates with the garden club, leaving plants undisturbed.","Reflect and share learning"),
],
"market_adventure": [
("The Missing Stall Signs","Amani","Several market signs have blown away.","Amani checks the market lanes with the organiser, keeping walkways clear.","Zuri","We can make replacements with the organiser.","Zuri measures sign cards at a safe table.","Help the community"),
("A Strange Trail","Kito","I hear paper flapping near the covered walkway.","Kito spots a loose paper sign from the public walkway.","Nia","Let's not chase anything into the road.","Nia points out the safe pedestrian route.","Choose safe routes"),
("Count the Stalls","Amani","The organiser's list has twelve stalls in this section.","Amani compares the stall list with the numbered map.","Kito","Two stall numbers are missing from the board.","Kito checks the list aloud with the organiser.","Use lists and numbers"),
("A Rainy Complication","Nia","Rain is blowing under the shelter edge.","Nia notices water gathering near a walkway and alerts the organiser.","Zuri","I'll keep the sign materials dry while adults check the roof.","Zuri moves supplies to the approved dry table.","Keep people safe"),
("A Fair Price Puzzle","Kito","These baskets have different prices and different sizes.","Kito reads the labels with a seller and compares quantities.","Amani","Let's compare the cost fairly.","Amani writes the figures on a reusable slate.","Everyday numeracy"),
("Signs That Last","Zuri","These larger letters are easier to read.","Zuri prepares bold, high-contrast sign prototypes for approval.","Nia","Place them where everyone can see without blocking access.","Nia checks the proposed sign positions.","Accessible communication"),
("The Market Reopens","Amani","Every stall has its correct sign again.","The organiser installs approved signs while the team checks the map.","Kito","The list helped us catch the missing numbers.","Kito hands the completed checklist to the organiser.","Check completed work"),
("A Team Thank-you","Nia","The market is easier to navigate for everyone.","Families follow the new signs through the clear walkway.","All four","Brightpath Crew: useful ideas make stronger communities!","The four heroes thank the sellers and organiser.","Community contribution"),
],
"clean_neighbourhood": [
("The Blocked Footpath","Amani","The usual footpath is blocked by scattered litter.","Amani checks the notice map and identifies a safe alternate route.","Nia","Tell the community leader before we start.","Nia spots a sharp object and keeps everyone back.","Never handle hazardous waste"),
("A Message on the Wind","Kito","The community notice is flapping loose.","Kito reads the clean-up announcement aloud.","Zuri","We can prepare a sorting station with adults.","Zuri arranges large labelled sorting cards on a table.","Communicate clearly"),
("The Sorting Plan","Nia","Clean paper and plastic need different collection points.","Nia checks the organiser's local sorting instructions.","Amani","I'll mark the stations on the map.","Amani draws a route that keeps the path open.","Follow local guidance"),
("A Safe Clean-up","Zuri","We can collect only safe items with adult supervision.","Adults provide gloves and tools; children handle only approved safe litter.","Kito","That sharp piece stays for the adult team.","Kito alerts the leader and keeps others away.","Safeguarding first"),
("A Drain Warning","Nia","The drain is covered. We must not climb in or lift it.","Nia warns the group and calls the maintenance team.","Amani","The map can show where the blockage was seen.","Amani marks the location from the footpath.","Call experts when needed"),
("A Clearer Path","Zuri","The adults have cleared the hazard.","The maintenance team confirms the path is safe before use.","Kito","Let's make a reminder sign about keeping drains clear.","Kito helps write a friendly noticeboard message.","Prevent future problems"),
("The Neighbourhood Check","Amani","The path is open and collection points are labelled.","The heroes walk the approved route with the community leader.","Nia","The drain team has finished its inspection too.","Nia checks the public update with the leader.","Verify the result"),
("The Brightpath Pledge","All four","A clean neighbourhood takes everyone's care.","The four heroes stand with neighbours beside the clear footpath.","Zuri","Small safe actions can make a big difference.","The community shares its next month's clean-up plan.","Sustained community action"),
],
}


# The final panel on each page advances the plot instead of repeating a generic
# team slogan. Each beat records a visible consequence or a new decision.
BRIGHTPATH_THIRD_PANELS = {
    "garden_mystery": [
        ("Kito", "I'll record which row changes first.", "Kito writes the first observation and date in his pocket notebook.", "He crouches beside the path, then carefully marks the notebook."),
        ("Nia", "The sound is strongest near the tank.", "Nia compares her rain-gauge notes with Kito's sound reading.", "She holds the notebook beside the gauge and compares both records."),
        ("Zuri", "The model route matches the wet patch.", "Zuri rotates the tabletop model so everyone can see the matching bend.", "She turns the model and invites the others to inspect the route."),
        ("Amani", "Our map narrows the search to the tank.", "Amani circles the tank marker and shows Ms Asha the team's evidence.", "She traces the route on the map while the others lean in."),
        ("Nia", "I'll note the repair before we check the plants.", "Nia records Ms Asha's confirmed finding while the children remain behind the safe line.", "She writes carefully, glancing back to keep the group at a safe distance."),
        ("Kito", "Let's compare the next soil check with today's notes.", "Kito places the dated observation sheet beside the garden board.", "He clips the record to the board and points to the next check date."),
        ("Amani", "The follow-up notes show the beds are recovering.", "Amani compares the new readings with the first map and shares the result with the club.", "She turns the two records side by side as the club listens."),
        ("Zuri", "Our labels and checks will help the next garden team.", "Zuri hands the finished watering guide to the garden club coordinator.", "She passes over the guide while the others point out its simple steps."),
    ],
    "market_adventure": [
        ("Kito", "I'll list every sign that needs replacing.", "Kito starts a numbered checklist with the market organiser.", "He checks each lane on the map and writes the missing numbers."),
        ("Amani", "The safe route keeps us away from traffic.", "Amani marks the public walkway on the shared market map.", "She holds the map open as Nia confirms the crossing point."),
        ("Zuri", "The checklist gives us the exact gaps.", "Zuri lays the measured sign cards beside the organiser's numbered list.", "She lines up the cards and checks each number against the list."),
        ("Amani", "We'll wait until the organiser says the area is safe.", "Amani moves the team's work plan to the dry table away from the wet walkway.", "She gathers the checklist and guides the others back under shelter."),
        ("Nia", "Let's make sure the comparison uses the same units.", "Nia checks that the basket quantities are recorded consistently before anyone compares prices.", "She points from the price labels to the matching quantity notes."),
        ("Kito", "A clear sign should work from the other side of the lane too.", "Kito checks the sample lettering from a normal viewing distance with the organiser.", "He walks to the marked viewing point and gives a thumbs-up to the larger lettering."),
        ("Zuri", "The organiser has checked each sign against the list.", "Zuri places the completed checklist in the market office folder.", "She ticks the final item and hands the folder to the organiser."),
        ("Amani", "Next market day, the map and list will be ready.", "Amani pins the updated map beside the organiser's approved information board.", "She smooths the map flat while families begin using the signs."),
    ],
    "clean_neighbourhood": [
        ("Kito", "I'll tell the leader exactly where we saw it.", "Kito marks the hazard location on the notice map without approaching it.", "He points from the safe path while the leader records the location."),
        ("Nia", "Everyone knows where to wait and where not to go.", "Nia places a clear waiting marker beside the adult-supervised sorting area.", "She checks the marker is visible without narrowing the walkway."),
        ("Zuri", "The labels will stop clean items being mixed up.", "Zuri tests the large sorting labels with the community organiser.", "She places each label at eye level and checks it can be read clearly."),
        ("Amani", "The leader has assigned the safe jobs.", "Amani reads the agreed task list aloud before the supervised clean-up begins.", "She points to each task as neighbours gather with the organiser."),
        ("Kito", "The maintenance team has the location and the warning.", "Kito gives the marked map to the maintenance lead from the public path.", "He holds the map steady while the adult confirms the location."),
        ("Nia", "We'll keep the notice up after the clean-up.", "Nia checks that the prevention message is posted where neighbours can read it.", "She steps back with the organiser to check the notice is visible."),
        ("Zuri", "The final check confirms the route is clear.", "Zuri compares the approved route map with the community leader's safety confirmation.", "She follows the map with one finger as the leader confirms each point."),
        ("Kito", "I'll add the next check date to the community board.", "Kito writes the follow-up date beneath the neighbourhood clean-up plan.", "He pins the dated plan to the board as neighbours gather around."),
    ],
}



# Explicit bridges make each page's result cause the next page's action.
# Each bridge is stored once and attached to both neighbouring pages.
BRIGHTPATH_SCENE_TRANSITIONS = {
    "garden_mystery": [
        "The first comparison shows uneven watering, so the team listens for where the water may be escaping.",
        "The sound gives them a location to investigate, so Amani checks the garden plan against the wet patch.",
        "The map and soil boundary narrow the search, so Zuri tests the suspected route with a safe tabletop model.",
        "The model points towards the tank, so the adult coordinator checks the real equipment while the children stay back.",
        "The adult confirms a loose outlet fitting, so the team prepares clear watering labels for use after the repair.",
        "With the fitting repaired and zones labelled, the team monitors the beds instead of assuming the fix worked.",
        "The follow-up observations show recovery, so the team shares a practical guide with the next garden group.",
    ],
    "market_adventure": [
        "The missing signs create confusion, so Kito starts a numbered list of what must be replaced.",
        "The list identifies the gaps, so Amani maps a safe route for checking the affected stalls.",
        "The team reaches the stalls safely, but rain changes the working conditions, so supplies are moved under shelter.",
        "Once the work area is safe, the team compares basket prices fairly using matching quantities and units.",
        "The comparison is complete, so Zuri prepares larger sign samples and Kito checks their readability from a distance.",
        "The approved signs are installed, so the organiser checks every position against the original list.",
        "The completed checklist confirms the signs are restored, so the updated map is posted for the next market day.",
    ],
    "clean_neighbourhood": [
        "The blocked path and sharp object make the route unsafe, so the team reports the hazard and prepares an adult-led plan.",
        "The leader approves a safe work area, so the team sets up labelled sorting stations away from the blocked path.",
        "The sorting plan is ready, so adults supervise collection of safe litter while the children avoid hazardous items.",
        "The sharp object remains for the adult team, which prompts Nia to report a separate concern about the covered drain.",
        "The maintenance team is called and checks the drain, so the children prepare a prevention notice without approaching it.",
        "After the maintenance team confirms the hazard is cleared, the group checks the approved route and posts the reminder.",
        "The route and notice have been checked, so the community sets a dated follow-up plan to keep the improvement going.",
    ],
}

def create_comic_plan(
    output: str | Path, title: str = "The Brightpath Crew: The Garden Mystery",
    age_band: str = "6-8", pages: int = 8,
    variation_seed: int = 0,
    topic_lens: str | None = None,
) -> Path:
    """Create an original BrightSprout superhero comic with coherent panel-by-panel action."""
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("comic books require at least 8 pages")
    if topic_lens is not None:
        if topic_lens not in BRIGHTPATH_STORY_ARCS:
            raise ValueError(f"Unsupported comic story lens: {topic_lens}")
        scenes = BRIGHTPATH_STORY_ARCS[topic_lens]
    else:
        # Default comics use the original, continuity-locked Brightpath cast.
        available_arcs = tuple(BRIGHTPATH_STORY_ARCS)
        topic_lens = available_arcs[variation_seed % len(available_arcs)]
        scenes = BRIGHTPATH_STORY_ARCS[topic_lens]
    if pages > len(scenes):
        raise ValueError(f"comic scripts currently support at most {len(scenes)} distinct scenes")
    from brightsprout.character_bible import build_character_bible

    character_bible = build_character_bible(BRIGHTPATH_HEROES)
    voice_by_name = {hero["name"]: hero for hero in BRIGHTPATH_HEROES}
    pages_data = []
    third_panel_beats = BRIGHTPATH_THIRD_PANELS[topic_lens]
    for index, scene in enumerate(scenes[:pages]):
        heading, first_name, first_line, first_visual, second_name, second_line, second_visual, takeaway = scene
        third_name, third_line, third_visual, third_acting = third_panel_beats[index]
        panels = [
            {
                "panel_number": 1, "visual": first_visual, "character": first_name,
                "dialogue": first_line,
                "acting": f"Show {first_name} actively carrying out this scene's discovery: {first_visual} Use a clear gesture and focused expression.",
                "voice_direction": voice_by_name[first_name]["voice"],
                "narrative_role": "scene_setup_or_discovery",
            },
            {
                "panel_number": 2, "visual": second_visual, "character": second_name,
                "dialogue": second_line,
                "acting": f"Show {second_name} responding to the new clue or problem: {second_visual} Make the response visibly different from panel one.",
                "voice_direction": voice_by_name[second_name]["voice"] if second_name in voice_by_name else "A shared team line; keep each child's delivery lively and distinct.",
                "narrative_role": "evidence_or_decision",
            },
            {
                "panel_number": 3, "visual": third_visual, "character": third_name,
                "dialogue": third_line, "acting": third_acting,
                "voice_direction": voice_by_name[third_name]["voice"] if third_name in voice_by_name else "A shared team line; keep each child's delivery lively and distinct.",
                "narrative_role": "consequence_or_next_step",
            },
        ]
        transitions = BRIGHTPATH_SCENE_TRANSITIONS[topic_lens]
        pages_data.append({
            "page_id": f"page-{index + 1:03d}",
            "heading": heading,
            "panels": panels,
            "story_beat": "ordered_adventure_scene",
            "continuity_from_previous": (
                "Opening scene establishes the problem."
                if index == 0 else transitions[index - 1]
            ),
            "sets_up_next": (
                transitions[index] if index < len(transitions) else
                "The resolved story is shared with the community."
            ),
            "learning_takeaway": takeaway,
            "illustration_required": True,
        })
    plan = _base(title, "comic", age_band, pages_data)
    plan["series"] = {
        "universe": "BrightSprout Original Stories",
        "team_name": "The Brightpath Crew",
        "hero_team_motto": "Clues first, teamwork always",
        "originality_policy": "Use BrightSprout's original character identities, settings and storylines. Do not imitate existing superhero franchises, costumes, logos or signature powers.",
    }
    plan["characters"] = character_bible
    plan["hero_profiles"] = BRIGHTPATH_HEROES
    plan["story_arc"] = topic_lens
    plan["visual_requirements"] = [
        "preserve each hero's locked face, proportions, costume, badge, palette and signature tools across every panel",
        "show purposeful movement, expressive acting and varied camera angles",
        "use clear panel order and legible speech balloons with enough space for lettering",
        "keep tools age-appropriate; adults handle hazards, repairs, heights and dangerous materials",
        "no copyrighted characters, logos, costumes, signature powers or imitation of named artists",
    ]
    plan["content_status"] = "original_hero_comic_script_artwork_and_visual_review_required"
    return _save(output, plan)
