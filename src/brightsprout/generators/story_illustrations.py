"""Category-aware illustration planning for general-purpose storybooks.

This creates prompt and continuity packages only. It does not render images or
certify artistic quality. The package is compatible with later provider adapters.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from brightsprout.character_bible import build_character_bible, character_prompt_block
from brightsprout.book_types import BookPlanError, validate_book_plan

SUPPORTED = {"picture_book", "storybook", "fairy_tale_folktale"}

def _safe_slug(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-") or "page"

def create_story_illustration_plan(plan_path: str | Path, output_path: str | Path) -> Path:
    """Build consistent page prompts and reusable character-sheet prompts."""
    source = Path(plan_path)
    try:
        plan: dict[str, Any] = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read book plan: {exc}") from exc
    validate_book_plan(plan)
    if plan["category"] not in SUPPORTED:
        raise BookPlanError(f"Illustration planner currently supports: {', '.join(sorted(SUPPORTED))}")
    pages = plan["pages"]
    if any(not str(page.get("scene_description") or page.get("illustration_brief") or page.get("content") or "").strip() for page in pages):
        raise BookPlanError("Every illustrated story page needs scene_description, illustration_brief or content")

    characters = build_character_bible(plan.get("characters", []))
    locks = character_prompt_block(characters)
    style = plan.get("art_direction", (
        "Create an original, polished children's book illustration with expressive "
        "character acting, clear silhouettes, appealing colour harmony, rich but "
        "uncluttered environments, and readable visual storytelling."
    ))
    global_rules = (
        "Portrait children's book composition. Create a complete, story-specific scene with an expressive focal character, readable action and emotion, layered setting details and clear visual hierarchy. Vary camera distance, angle, pose and staging from page to page. Maintain identical character proportions, facial features, clothing, markings and fixed palette throughout the book. Avoid generic clip-art, crude geometric scenery, empty backgrounds and static front-facing poses. Keep all important subjects inside "
        "the safe area, leave a calm text-safe region as specified per page, avoid "
        "lettering, captions, logos, watermarks and borders. Maintain the same "
        "visual language, character proportions and palette across every page. "
        "Do not imitate copyrighted characters or a named living artist."
    )
    character_sheets = [
        {
            "character_id": item["character_id"],
            "name": item["name"],
            "prompt": (
                f"Create a clean character reference sheet for {item['name']}, "
                f"a {item['species']}. {item['silhouette']}. Signature details: "
                f"{item['signature_features']}. Fixed palette: {item['fixed_colour_palette']}. "
                "Show front, side and three-quarter views, plus several clear expressions "
                "and full-body poses. Plain neutral background, no text or labels."
            ),
        }
        for item in characters
    ]
    briefs = []
    for index, page in enumerate(pages, start=1):
        text = str(page.get("text", page.get("content", ""))).strip()
        scene = str(page.get("scene_description") or page.get("illustration_brief") or page.get("content")).strip()
        page_id = page["page_id"]
        prompt = (
            f"{style} {global_rules} {locks} "
            f"PAGE {index} SCENE: {scene} "
            f"STORY CONTEXT (for visual interpretation only, do not render text): {text} "
            "Show a specific action and readable emotion; avoid static front-facing poses. "
            "Use a fresh composition that advances the story, not a repeated scene."
        )
        briefs.append({
            "page_id": page_id,
            "page_number": index,
            "story_beat": page.get("story_beat"),
            "scene_description": scene,
            "story_text": text,
            "text_safe_area": page.get("text_safe_area", "upper_third_or_lower_third_as_composition_allows"),
            "prompt": prompt,
            "negative_prompt": (
                "blurry, low resolution, inconsistent character design, extra limbs, "
                "duplicate characters, awkward anatomy, cropped faces, unreadable clutter, "
                "text, watermark, logo, border"
            ),
            "asset_filename": f"{_safe_slug(page_id)}.png",
            "continuity_reference_ids": [item["character_id"] for item in characters],
        })
    result = {
        "schema_version": 1,
        "book_id": plan["book_id"],
        "title": plan["title"],
        "category": plan["category"],
        "age_range": plan["age_range"],
        "artwork_status": "prompt_package_only_not_rendered",
        "provider": "not_selected",
        "character_bible": characters,
        "character_reference_sheets": character_sheets,
        "character_consistency_note": (
            "Text prompts and reference sheets are production aids, not proof of visual identity. "
            "Generated pages must be checked for identity drift and scene correctness."
        ),
        "pages": briefs,
        "quality_gates": [
            "review character identity against approved reference sheets",
            "review scene-to-story alignment on every page",
            "check pose, expression, anatomy, composition and age suitability",
            "check text-safe space and trim/bleed before layout",
            "inspect final printed-size proofs; technical image checks alone are insufficient",
        ],
    }
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
