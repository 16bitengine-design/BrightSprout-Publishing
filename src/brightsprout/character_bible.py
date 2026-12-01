"""Stable character design bibles for consistent illustrated book production.

Textual design locks improve prompt consistency but do not guarantee visual identity;
reference-image conditioning and visual review remain necessary.
"""
from __future__ import annotations

import re
from typing import Any

SPECIES_DESIGNS = {
    "elephant": {"silhouette": "large rounded body, four sturdy legs, broad ears and a gently curved trunk", "signature": "small star-shaped patch on the left ear", "palette": "soft slate blue-grey with warm peach inner ears"},
    "tortoise": {"silhouette": "compact body, short sturdy legs and a clearly domed shell", "signature": "three pale curved markings on the front-left shell plate", "palette": "leaf green skin and warm moss-green shell"},
    "weaver bird": {"silhouette": "small rounded bird, short beak, neat wings and slim legs", "signature": "two small golden feather tips above the right eye", "palette": "warm golden yellow with chestnut wing accents"},
    "monkey": {"silhouette": "small agile body, rounded head, long curling tail and expressive hands", "signature": "one tiny curl of hair at the crown", "palette": "warm cocoa brown with a lighter cream muzzle"},
    "lion": {"silhouette": "young sturdy cub with rounded paws, large head and soft mane", "signature": "small tuft at the end of the tail", "palette": "honey gold with a deeper amber mane"},
    "giraffe": {"silhouette": "tall gentle body, long neck, slim legs and two short ossicones", "signature": "distinct rounded patches and a small notch in the left ear", "palette": "sunny ochre with warm brown patches"},
    "rabbit": {"silhouette": "small rounded body, long upright ears and oversized hind feet", "signature": "one ear bends gently outward", "palette": "soft cream with warm russet ear tips"},
    "turtle": {"silhouette": "low rounded body, sturdy short legs and a smooth shell", "signature": "small crescent marking on the shell", "palette": "sage green with muted teal shell"},
    "bird": {"silhouette": "small rounded body, short beak, compact wings and expressive eyes", "signature": "one distinctive feather curl on the crown", "palette": "sky blue with warm yellow chest"},
    "fox": {"silhouette": "slim compact body, pointed ears, soft muzzle and full bushy tail", "signature": "white tail tip and a small dark patch on the right forepaw", "palette": "warm russet with cream chest"},
    "bear": {"silhouette": "stocky rounded body, broad paws, round ears and short muzzle", "signature": "small cream crescent on the chest", "palette": "warm chestnut with honey-brown muzzle"},
}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def build_character_bible(characters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return immutable, repeatable visual design records for named characters."""
    if not isinstance(characters, list):
        raise ValueError("characters must be a list")
    bible: list[dict[str, Any]] = []
    seen: set[str] = set()
    for character in characters:
        if not isinstance(character, dict):
            raise ValueError("each character must be an object")
        name = str(character.get("name", "")).strip()
        species = str(character.get("species", "")).strip().lower()
        if not name or not species:
            raise ValueError("each character requires a name and species")
        key = name.casefold()
        if key in seen:
            raise ValueError(f"duplicate character name: {name}")
        seen.add(key)
        design = SPECIES_DESIGNS.get(species, {
            "silhouette": f"recognisable, child-friendly {species} anatomy",
            "signature": "one simple, clearly visible signature detail",
            "palette": "a harmonious, age-appropriate natural palette",
        })
        identity = {
            "character_id": _slug(name),
            "name": name,
            "species": species,
            "role": character.get("role", "supporting character"),
            "personality": character.get("personality", "friendly and expressive"),
            "visual_identity": character.get("visual_identity", ""),
            "silhouette": design["silhouette"],
            "signature_features": design["signature"],
            "fixed_colour_palette": design["palette"],
            "continuity_rules": [
                "keep face shape, eye placement, body proportions and markings unchanged",
                "keep signature features on the same side and in the same position",
                "do not change clothing, accessories or palette between pages",
                "vary pose, expression and gesture while preserving identity",
            ],
        }
        bible.append(identity)
    return bible


def character_prompt_block(characters: list[dict[str, Any]]) -> str:
    """Format stable character identities for image-generation prompts."""
    if not characters:
        return ""
    records = []
    for item in characters:
        records.append(
            f"{item['name']} ({item['species']}): {item['silhouette']}; "
            f"signature feature: {item['signature_features']}; "
            f"fixed palette: {item['fixed_colour_palette']}; "
            f"personality: {item['personality']}. Preserve this exact design."
        )
    return "CHARACTER DESIGN LOCKS (keep identities consistent across the entire book): " + " ".join(records)
