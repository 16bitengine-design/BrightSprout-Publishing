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
                "options", "choices", "activity", "answers", "fact", "why_it_matters",
                "explore", "learning_takeaway"):
        value = page.get(key)
        if isinstance(value, str):
            values.append(value)
        elif isinstance(value, list):
            values.extend(str(item) for item in value)
    panels = page.get("panels", [])
    if isinstance(panels, list):
        for panel in panels:
            if isinstance(panel, dict):
                for key in ("visual", "character", "dialogue", "acting"):
                    value = panel.get(key)
                    if isinstance(value, str):
                        values.append(value)
    return " ".join(values).strip()


def _companion_answers(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    companion = plan.get("companion_edition") or {}
    pages = companion.get("pages", []) if isinstance(companion, dict) else []
    answers: dict[str, dict[str, Any]] = {}
    for page in pages if isinstance(pages, list) else []:
        for item in page.get("answers", []) if isinstance(page, dict) else []:
            identifier = item.get("question_id") or item.get("puzzle_id")
            if identifier:
                answers[str(identifier)] = item
    return answers


def _expected_arithmetic(prompt: str) -> int | None:
    match = re.fullmatch(r"\s*(\d+)\s*([+−×÷-])\s*(\d+)\s*=\s*_+\s*", prompt)
    if not match:
        return None
    left, operator, right = int(match.group(1)), match.group(2), int(match.group(3))
    if operator == "+":
        return left + right
    if operator in {"-", "−"}:
        return left - right
    if operator == "×":
        return left * right
    if operator == "÷" and right and left % right == 0:
        return left // right
    return None


def _expected_puzzle_answer(puzzle: dict[str, Any]) -> Any:
    kind = puzzle.get("type")
    prompt = str(puzzle.get("prompt", ""))
    if kind == "number_sequence":
        values = [int(value) for value in re.findall(r"\d+", prompt)]
        if len(values) >= 3:
            steps = [b - a for a, b in zip(values, values[1:])]
            if len(set(steps)) == 1:
                return values[-1] + steps[0]
    elif kind == "simple_math":
        match = re.fullmatch(r"\s*(\d+)\s*\+\s*_+\s*=\s*(\d+)\s*", prompt)
        if match:
            return int(match.group(2)) - int(match.group(1))
    elif kind == "logic_equation":
        match = re.fullmatch(r"\s*(\d+)\s*[×x]\s*\?\s*=\s*(\d+)\s*", prompt)
        if match and int(match.group(1)) and int(match.group(2)) % int(match.group(1)) == 0:
            return int(match.group(2)) // int(match.group(1))
    elif kind == "word_order":
        items = puzzle.get("items")
        if isinstance(items, list) and items:
            if all(str(item).isdigit() for item in items):
                ordered = sorted((str(item) for item in items), key=int)
            else:
                ordered = sorted((str(item) for item in items), key=str.casefold)
            return ", ".join(ordered)
    elif kind == "odd_one_out":
        options = puzzle.get("options")
        answer = puzzle.get("answer")
        return answer if isinstance(options, list) and answer in options else None
    elif kind == "shape_pattern":
        symbols = prompt.replace("?", "").split()
        for period in range(1, len(symbols) // 2 + 1):
            if all(symbols[index] == symbols[index % period] for index in range(len(symbols))):
                return symbols[len(symbols) % period]
    return None


def _assessment_integrity_issues(plan: dict[str, Any]) -> list[str]:
    """Cross-check computed arithmetic and supported puzzle answers against answer keys."""
    pages = plan.get("pages", [])
    answers = _companion_answers(plan)
    issues: list[str] = []
    if plan.get("subject") == "mathematics":
        for page_number, page in enumerate(pages, start=1):
            for question in page.get("questions", []):
                identifier = str(question.get("question_id", ""))
                expected = _expected_arithmetic(str(question.get("prompt", "")))
                answer = answers.get(identifier)
                if expected is None:
                    issues.append(f"Math page {page_number}: unsupported or malformed arithmetic prompt {identifier}")
                elif answer is None or answer.get("answer") != expected:
                    issues.append(f"Math page {page_number}: answer key mismatch for {identifier}")
    if plan.get("category") == "puzzle":
        for page_number, page in enumerate(pages, start=1):
            for puzzle in page.get("puzzles", []):
                identifier = str(puzzle.get("puzzle_id", ""))
                answer = answers.get(identifier)
                if answer is None or not str(answer.get("explanation", "")).strip():
                    issues.append(f"Puzzle page {page_number}: missing answer or explanation for {identifier}")
                    continue
                if puzzle.get("type") == "odd_one_out":
                    if answer.get("answer") not in puzzle.get("options", []):
                        issues.append(f"Puzzle page {page_number}: odd-one-out answer is not one of the options for {identifier}")
                    continue
                expected = _expected_puzzle_answer(puzzle)
                if expected is None:
                    issues.append(f"Puzzle page {page_number}: cannot automatically verify {identifier} ({puzzle.get('type')})")
                elif str(answer.get("answer")) != str(expected):
                    issues.append(f"Puzzle page {page_number}: incorrect answer for {identifier}")
    return issues


def _comic_name_key(value: str) -> str:
    """Normalize harmless team-name variants without weakening individual hero checks."""
    normalized = " ".join(value.casefold().split())
    return normalized[4:] if normalized.startswith("the ") else normalized


def _comic_integrity_issues(plan: dict[str, Any]) -> list[str]:
    """Validate panel structure and references against the comic's own character bible."""
    issues: list[str] = []
    pages = plan.get("pages", [])
    known = {
        _comic_name_key(str(hero.get("name", "")))
        for hero in plan.get("hero_profiles", [])
        if isinstance(hero, dict) and str(hero.get("name", "")).strip()
    }
    team_name = str((plan.get("series") or {}).get("team_name", "")).strip()
    if team_name:
        known.add(_comic_name_key(team_name))
        known.add(_comic_name_key(team_name.removeprefix("The ")))
    # These labels refer to the established team as a group, not new characters.
    known.update({"all four", "the team"})
    for page_number, page in enumerate(pages, start=1):
        panels = page.get("panels") if isinstance(page, dict) else None
        if not isinstance(panels, list) or len(panels) < 3:
            issues.append(f"Comic page {page_number}: at least three structured panels are required")
            continue
        numbers = [panel.get("panel_number") for panel in panels if isinstance(panel, dict)]
        if len(numbers) != len(panels) or numbers != list(range(1, len(panels) + 1)):
            issues.append(f"Comic page {page_number}: panel numbers must be sequential from 1")
        for panel_number, panel in enumerate(panels, start=1):
            if not isinstance(panel, dict):
                issues.append(f"Comic page {page_number}, panel {panel_number}: panel must be an object")
                continue
            for field in ("visual", "dialogue", "character", "acting"):
                if not str(panel.get(field, "")).strip():
                    issues.append(f"Comic page {page_number}, panel {panel_number}: missing {field}")
            dialogue = str(panel.get("dialogue", "")).strip()
            age_range = plan.get("age_range") or {}
            if age_range.get("max_age", 13) <= 8 and len(_WORD.findall(dialogue)) > 14:
                issues.append(
                    f"Comic page {page_number}, panel {panel_number}: dialogue exceeds "
                    "the 14-word speech-balloon guide for ages 6-8"
                )
            character = str(panel.get("character", "")).strip()
            if character and known and _comic_name_key(character) not in known:
                issues.append(f"Comic page {page_number}, panel {panel_number}: unknown character reference '{character}'")
        if not str(page.get("learning_takeaway", "")).strip():
            issues.append(f"Comic page {page_number}: learning takeaway is missing")
    return issues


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

    comic_issues = _comic_integrity_issues(plan) if plan.get("category") == "comic" else []
    blockers.extend(comic_issues)

    assessment_issues = _assessment_integrity_issues(plan)
    blockers.extend(assessment_issues)
    if plan.get("category") == "puzzle" and any(
        puzzle.get("type") == "odd_one_out"
        for page in pages for puzzle in page.get("puzzles", [])
    ):
        warnings.append("Odd-one-out classifications require human semantic review; automated checks only confirm answer-option matching")

    return {
        "schema_version": 1,
        "check_type": "automated_editorial_educational_preflight",
        "automated_only": True,
        "human_review_required": True,
        "pages_checked": len(pages),
        "word_count": total_words,
        "assessment_integrity": {
            "checked": plan.get("subject") == "mathematics" or plan.get("category") == "puzzle",
            "issues": assessment_issues,
            "passed": not assessment_issues,
        },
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
