"""Verified arithmetic workbook planning for BrightSprout.

The first educational specialist is deliberately narrow: arithmetic workbooks.
Problems are generated with age-banded limits and answers are computed by the
same explicit operation rules. Plans still require editorial review before sale.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

AGE_LIMITS = {
    "3-5": {"min": 0, "max": 10, "operations": ("addition",)},
    "6-8": {"min": 0, "max": 100, "operations": ("addition", "subtraction")},
    "9-10": {"min": 0, "max": 1000, "operations": ("addition", "subtraction", "multiplication")},
    "11-13": {"min": 0, "max": 10000, "operations": ("addition", "subtraction", "multiplication", "division")},
}

def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "math-workbook"

def _problem(operation: str, a: int, b: int) -> tuple[str, int]:
    if operation == "addition":
        return f"{a} + {b} = ____", a + b
    if operation == "subtraction":
        a, b = max(a, b), min(a, b)
        return f"{a} − {b} = ____", a - b
    if operation == "multiplication":
        return f"{a} × {b} = ____", a * b
    if operation == "division":
        divisor = max(1, b)
        dividend = a * divisor
        return f"{dividend} ÷ {divisor} = ____", a
    raise ValueError(f"Unsupported operation: {operation}")

def _problems_for_page(operation: str, page_index: int, low: int, high: int, variation_seed: int = 0) -> list[dict[str, Any]]:
    span = high - low + 1
    problems = []
    for index in range(6):
        # Deterministic, varied values with no dependency on runtime randomness.
        if operation == "multiplication":
            operand_high = min(high, 12 if high <= 1000 else 100)
            a = 1 + (((page_index + variation_seed * 7) * 17 + index * 11 + 3) % operand_high)
            b = 1 + (((page_index + variation_seed * 11) * 7 + index * 13 + 5) % operand_high)
        elif operation == "division":
            quotient_high, divisor_high = min(high, 100), 12
            a = 1 + ((page_index * 17 + index * 11 + 3) % quotient_high)
            b = 1 + ((page_index * 7 + index * 13 + 5) % divisor_high)
        else:
            a = low + ((page_index * 17 + index * 11 + 3 + variation_seed * 29) % span)
            b = low + ((page_index * 7 + index * 13 + 5 + variation_seed * 31) % span)
        prompt, answer = _problem(operation, a, b)
        problems.append({"question_id": f"q{page_index + 1}-{index + 1}", "prompt": prompt, "answer": answer})
    return problems

def create_math_workbook_plan(
    output: str | Path,
    title: str = "Maths Skills Builder",
    age_band: str = "6-8",
    pages: int = 8,
    operations: list[str] | None = None,
    variation_seed: int = 0,
) -> Path:
    """Create an age-banded arithmetic workbook with a computed answer-key companion."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    if age_band not in AGE_LIMITS:
        raise ValueError(f"age_band must be one of: {', '.join(AGE_LIMITS)}")
    if not isinstance(pages, int) or isinstance(pages, bool) or pages < 8:
        raise ValueError("educational workbook requires at least 8 pages")
    profile = AGE_LIMITS[age_band]
    selected = operations or list(profile["operations"])
    if not selected or len(selected) != len(set(selected)):
        raise ValueError("select one or more unique arithmetic operations")
    unsupported = set(selected) - set(profile["operations"])
    if unsupported:
        raise ValueError(f"Operations not suitable for age band {age_band}: {', '.join(sorted(unsupported))}")
    ordered = [op for op in profile["operations"] if op in selected]
    page_plans = []
    answer_pages = []
    for page_index in range(pages):
        operation = ordered[page_index % len(ordered)]
        questions = _problems_for_page(operation, page_index, profile["min"], profile["max"], variation_seed)
        page_questions = []
        for question in questions:
            item = {"question_id": question["question_id"], "prompt": question["prompt"]}
            # Early arithmetic is grounded in countable objects before children meet abstract symbols.
            if age_band in {"3-5", "6-8"} and operation in {"addition", "subtraction"}:
                left, right = [int(part.strip()) for part in question["prompt"].split("=")[0].replace("−", "-").split("+" if operation == "addition" else "-")]
                if left + right <= 20:
                    item["visual_model"] = {
                    "kind": "countable_objects", "object": "mango",
                    "left_count": left, "right_count": right,
                    "instruction": "Count the mangoes in both groups. How many are there altogether?" if operation == "addition" else "Count the mangoes, then take away the second group.",
                    }
            page_questions.append(item)
        page_plans.append({
            "page_id": f"page-{page_index + 1:03d}",
            "page_number": page_index + 1,
            "section": operation,
            "instruction": ("Count the mangoes in each group, then solve. Write your answer." if age_band in {"3-5", "6-8"} and operation in {"addition", "subtraction"} else f"Solve each {operation} problem. Write your answers in the spaces provided."),
            "questions": page_questions,
        })
        answer_pages.append({
            "page_id": f"answer-{page_index + 1:03d}",
            "page_number": page_index + 1,
            "answers": [{"question_id": q["question_id"], "answer": q["answer"]} for q in questions],
        })
    plan = {
        "schema_version": 1,
        "book_id": _slug(title),
        "title": title.strip(),
        "category": "educational",
        "subject": "mathematics",
        "topic": "arithmetic",
        "age_range": {"min_age": int(age_band.split("-")[0]), "max_age": int(age_band.split("-")[1])},
        "trim_size": "A5",
        "pages": page_plans,
        "companion_edition": {"type": "solutions", "title": f"{title.strip()} — Answer Key", "pages": answer_pages},
        "difficulty": "progressive",
        "content_validation": {
            "answers_computed_programmatically": True,
            "visual_models_included_for_early_arithmetic": age_band in {"3-5", "6-8"} and set(ordered).issubset({"addition", "subtraction"}),
            "question_count": sum(len(page["questions"]) for page in page_plans),
            "editorial_review_required": True,
        },
        "production_status": "draft_requires_editorial_and_layout_quality_checks",
    }
    from brightsprout.book_types import validate_book_plan
    validate_book_plan(plan)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
