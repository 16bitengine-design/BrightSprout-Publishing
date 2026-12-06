"""Deterministic, answer-checked puzzle-book planning for BrightSprout.

Puzzle types use supplied symbols, numbers and words: children circle, select,
complete or solve. No free-drawing tasks are generated. The companion edition
contains an answer and a short explanation for every puzzle ID.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

AGE_PROFILES = {
    "3-5": {"min": 3, "max": 5, "puzzles": ("shape_pattern", "odd_one_out")},
    "6-8": {"min": 6, "max": 8, "puzzles": ("number_sequence", "odd_one_out", "simple_math")},
    "9-10": {"min": 9, "max": 10, "puzzles": ("number_sequence", "simple_math", "word_order")},
    "11-13": {"min": 11, "max": 13, "puzzles": ("number_sequence", "logic_equation", "word_order")},
}

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "puzzle-book"

def _make_puzzle(kind: str, page: int, index: int, age_band: str, variation_seed: int = 0) -> dict[str, Any]:
    pid = f"p{page + 1}-{index + 1}"
    seed = page * 5 + index + variation_seed * 37
    if kind == "shape_pattern":
        patterns = [
            ("● ▲ ● ▲ ● ?", "▲", "The pattern alternates a circle and a triangle."),
            ("★ ★ ○ ★ ★ ?", "○", "Each group has two stars followed by a circle."),
            ("■ ○ ○ ■ ○ ?", "○", "The pattern repeats one square and two circles."),
        ]
        prompt, answer, explanation = patterns[seed % len(patterns)]
        return {"puzzle_id": pid, "type": kind, "instruction": "Choose the symbol that comes next.", "prompt": prompt, "answer": answer, "explanation": explanation}
    if kind == "odd_one_out":
        sets = [
            (["apple", "banana", "carrot", "mango"], "carrot", "Carrot is a vegetable; the others are fruits."),
            (["cat", "dog", "goat", "eagle"], "eagle", "Eagle is a bird; the others are mammals."),
            (["bus", "bicycle", "car", "pencil"], "pencil", "Pencil is not a means of transport."),
            (["January", "March", "Monday", "July"], "Monday", "Monday is a day of the week; the others are months."),
        ]
        items, answer, explanation = sets[seed % len(sets)]
        return {"puzzle_id": pid, "type": kind, "instruction": "Circle the item that does not belong.", "options": items, "answer": answer, "explanation": explanation}
    if kind == "number_sequence":
        start = 2 + seed % 8
        step = 2 + seed % 3 if age_band != "11-13" else 3 + seed % 9
        values = [start + step * n for n in range(4)]
        return {"puzzle_id": pid, "type": kind, "instruction": "Find the rule and complete the sequence.", "prompt": ", ".join(map(str, values)) + ", ___", "answer": values[-1] + step, "explanation": f"Add {step} each time."}
    if kind == "simple_math":
        a, b = 3 + seed % 12, 2 + (seed * 3) % 9
        return {"puzzle_id": pid, "type": kind, "instruction": "Find the missing number.", "prompt": f"{a} + ___ = {a + b}", "answer": b, "explanation": f"{a + b} minus {a} equals {b}."}
    if kind == "logic_equation":
        a, b = 2 + seed % 8, 3 + (seed * 2) % 7
        return {"puzzle_id": pid, "type": kind, "instruction": "Work out the value of the missing number.", "prompt": f"{a} × ? = {a * b}", "answer": b, "explanation": f"{a * b} divided by {a} equals {b}."}
    if kind == "word_order":
        examples = [
            (["B", "A", "D", "C"], "A, B, C, D", "Put the letters in alphabetical order."),
            (["3", "1", "4", "2"], "1, 2, 3, 4", "Put the numbers in ascending order."),
            (["pear", "apple", "orange"], "apple, orange, pear", "Put the words in alphabetical order."),
        ]
        items, answer, explanation = examples[seed % len(examples)]
        return {"puzzle_id": pid, "type": kind, "instruction": "Put these in the correct order.", "items": items, "answer": answer, "explanation": explanation}
    raise ValueError(f"Unsupported puzzle type: {kind}")

def create_puzzle_book_plan(
    output: str | Path,
    title: str = "Brain Games for Bright Minds",
    age_band: str = "6-8",
    pages: int = 12,
    puzzle_types: list[str] | None = None,
    variation_seed: int = 0,
) -> Path:
    """Create progressive puzzle pages and a fully matched answer-key companion."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    if age_band not in AGE_PROFILES:
        raise ValueError(f"age_band must be one of: {', '.join(AGE_PROFILES)}")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 12:
        raise ValueError("puzzle books require at least 12 pages")
    profile = AGE_PROFILES[age_band]
    selected = puzzle_types or list(profile["puzzles"])
    if not selected or len(selected) != len(set(selected)):
        raise ValueError("select one or more unique puzzle types")
    unsupported = set(selected) - set(profile["puzzles"])
    if unsupported:
        raise ValueError(f"Puzzle types not suitable for age band {age_band}: {', '.join(sorted(unsupported))}")
    ordered = [kind for kind in profile["puzzles"] if kind in selected]
    page_plans, answer_pages = [], []
    for page_index in range(pages):
        puzzles = [_make_puzzle(ordered[(page_index + i) % len(ordered)], page_index, i, age_band, variation_seed) for i in range(4)]
        page_plans.append({
            "page_id": f"page-{page_index + 1:03d}",
            "page_number": page_index + 1,
            "page_type": "puzzle",
            "difficulty_stage": "foundation" if page_index < pages // 3 else ("developing" if page_index < 2 * pages // 3 else "challenge"),
            "instruction": "Read each puzzle carefully. Circle, choose, complete or solve the answers.",
            "puzzles": [{k: v for k, v in puzzle.items() if k not in {"answer", "explanation"}} for puzzle in puzzles],
        })
        answer_pages.append({
            "page_id": f"answer-{page_index + 1:03d}",
            "page_number": page_index + 1,
            "answers": [{"puzzle_id": puzzle["puzzle_id"], "answer": puzzle["answer"], "explanation": puzzle["explanation"]} for puzzle in puzzles],
        })
    plan = {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title.strip(),
        "category": "puzzle",
        "age_range": {"min_age": profile["min"], "max_age": profile["max"]},
        "trim_size": "A5",
        "pages": page_plans,
        "companion_edition": {"type": "answer_key", "title": f"{title.strip()} — Answer Key", "pages": answer_pages},
        "difficulty": "progressive",
        "content_validation": {
            "puzzle_count": pages * 4,
            "answer_key_complete": True,
            "answer_key_matches_puzzle_ids": True,
            "free_drawing_tasks": False,
            "editorial_review_required": True,
        },
        "production_status": "draft_requires_pedagogical_editorial_and_layout_quality_checks",
    }
    from brightsprout.book_types import validate_book_plan
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
