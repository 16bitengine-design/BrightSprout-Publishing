"""Automated editorial and educational preflight checks.

These deterministic checks flag objective defects; they do not replace a qualified
human editor, educator, safeguarding reviewer or fact checker.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Any

_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'-]*")
_UNSAFE = (
    (re.compile(r"(?i)drink\s+(?:bleach|detergent|cleaning fluid)"), "unsafe ingestion instruction"),
    (re.compile(r"(?i)play\s+with\s+(?:matches|fireworks)"), "unsafe fire instruction"),
    (re.compile(r"(?i)keep\s+(?:abuse|harm|danger)\s+secret"), "unsafe secrecy message"),
)


def _page_text(page: dict[str, Any]) -> str:
    values = []
    for key in ("heading", "text", "story_text", "page_text", "content", "instruction",
                "question", "scenario", "prompt", "task", "challenge", "poem",
                "options", "choices", "activity", "answers"):
        value = page.get(key)
        if isinstance(value, str):
            values.append(value)
        elif isinstance(value, list):
            values.extend(str(item) for item in value)
    return " ".join(values).strip()


def inspect_editorial_quality(plan: dict[str, Any]) -> dict[str, Any]:
    """Check content completeness, repetition, age metadata and basic safety red flags."""
    pages = plan.get("pages")
    blockers: list[str] = []
    warnings: list[str] = []
    if not isinstance(pages, list) or not pages:
        blockers.append("Book has no pages")
        pages = []
    if not str(plan.get("title", "")).strip():
        blockers.append("Book title is missing")
    if not isinstance(plan.get("age_range"), dict):
        blockers.append("Age range metadata is missing")
    elif not (0 <= plan["age_range"].get("min_age", -1) <= plan["age_range"].get("max_age", -1) <= 13):
        blockers.append("Age range must be valid and within ages 0–13")

    texts = [_page_text(page) for page in pages]
    empty = [index + 1 for index, text in enumerate(texts) if not text]
    if empty:
        blockers.append(f"Pages without reader-facing text or activity instructions: {empty[:12]}")
    normalized = [" ".join(text.casefold().split()) for text in texts if text]
    duplicates = [text for text, count in Counter(normalized).items() if count > 1 and len(text) > 20]
    if duplicates:
        blockers.append(f"{len(duplicates)} repeated page-content block(s) detected")
    if len(pages) < 8:
        blockers.append("Interior content is too short for the minimum production profile")

    age_range = plan.get("age_range") or {}
    max_age = age_range.get("max_age", 13)
    total_words = sum(len(_WORD.findall(text)) for text in texts)
    if max_age <= 5 and total_words > max(1200, len(pages) * 45):
        warnings.append("Text density may be too high for the youngest readers")
    if max_age <= 8 and total_words > max(2400, len(pages) * 90):
        warnings.append("Review sentence length and text density for the target age")
    if max_age >= 9 and total_words < len(pages) * 5:
        warnings.append("Content may be too sparse for the stated age range")

    for index, text in enumerate(texts, start=1):
        for pattern, label in _UNSAFE:
            if pattern.search(text):
                blockers.append(f"Page {index}: possible {label}; safeguarding review required")
    if plan.get("category") in {"storybook", "picture_book", "fairy_tale_folktale", "chapter_book"}:
        beats = [page.get("story_beat") or page.get("chapter_role") for page in pages]
        if not any(beat for beat in beats):
            warnings.append("Narrative pages have no explicit story-beat metadata")
        if len(set(beat for beat in beats if beat)) < 3:
            warnings.append("Narrative arc has fewer than three distinct marked stages")

    objective = plan.get("learning_objective") or plan.get("educational_objective")
    if plan.get("category") in {"educational", "early_learning", "puzzle", "activity", "life_skills", "stem_exploration"} and not objective:
        warnings.append("No explicit learning objective is recorded in the generated plan")

    return {
        "schema_version": 1,
        "check_type": "automated_editorial_educational_preflight",
        "automated_only": True,
        "human_review_required": True,
        "pages_checked": len(pages),
        "word_count": total_words,
        "blockers": blockers,
        "warnings": warnings,
        "passed": not blockers,
        "human_signoffs": {
            "editorial": "pending",
            "educational_accuracy": "pending",
            "safeguarding": "pending",
            "originality_and_rights": "pending",
        },
    }
