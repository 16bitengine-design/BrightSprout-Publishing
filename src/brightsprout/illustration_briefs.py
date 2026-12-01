"""Create structured, style-safe illustration briefs from approved page plans.

This creates production instructions only; it does not claim to render artwork.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

from brightsprout.production import REQUIRED_STORY_BEATS, ProductionError
from brightsprout.character_bible import build_character_bible, character_prompt_block


def create_illustration_briefs(manifest_path: str | Path, output_path: str | Path) -> Path:
    source = Path(manifest_path)
    data: dict[str, Any] = json.loads(source.read_text(encoding="utf-8"))
    pages = data.get("pages")
    if not isinstance(pages, list) or len(pages) < 36:
        raise ProductionError("Illustration planning requires at least 36 planned pages")
    if not data.get("title") or not data.get("book_id"):
        raise ProductionError("Book title and ID are required")
    story = data.get("book_type") == "fairy_tale_or_folktale"
    if story:
        declared = set(data.get("story_beats", []))
        covered = {page.get("story_beat") for page in pages}
        if REQUIRED_STORY_BEATS - declared or REQUIRED_STORY_BEATS - covered:
            raise ProductionError("Storyboard must declare and illustrate every required story beat")

    characters = build_character_bible(data.get("characters", []))
    character_lock = character_prompt_block(characters)
    briefs = []
    seen = set()
    for number, page in enumerate(pages, start=1):
        page_id = page.get("page_id")
        scene = (page.get("scene_description") or "").strip()
        if not page_id or page_id in seen or not scene:
            raise ProductionError(f"Page {number}: unique page_id and scene_description are required")
        seen.add(page_id)
        common = (
            f"Create an original, age-appropriate illustration for '{data['title']}'. "
            f"Page {number}. Scene: {scene}. Keep the composition clear, readable, "
            f"well-balanced, and suitable for A5 portrait printing. {character_lock} Do not imitate "
            "copyrighted characters, existing illustrations, or a named living artist."
        )
        briefs.append({
            "page_number": number,
            "page_id": page_id,
            "story_beat": page.get("story_beat"),
            "original_art_prompt": common + (
                " Render as crisp black-and-white coloring-book line art: pure white "
                "background, clean closed outlines, generous coloring spaces, no grey "
                "wash, gradients, shadows, hatching, lettering, watermark, or border."
            ),
            "solution_art_prompt": common + (
                " Render as a polished full-colour reference illustration matching "
                "the original composition and character details. Colours are examples, "
                "not mandatory answers. Do not add text, watermark, or border."
            ),
            "pairing_rule": "same characters, poses, scene composition and page identity",
        })
    result = {
        "schema_version": 1,
        "book_id": data["book_id"],
        "title": data["title"],
        "page_count": len(briefs),
        "artwork_status": "briefs_only_not_rendered",
        "character_bible": characters,
        "character_consistency_note": "Prompt-level identity locks only; visual consistency is not yet verified.",
        "pages": briefs,
    }
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
