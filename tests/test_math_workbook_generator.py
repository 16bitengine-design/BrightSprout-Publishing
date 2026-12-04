from __future__ import annotations

import json

import pytest

from brightsprout.generators.math_workbooks import create_math_workbook_plan


@pytest.mark.parametrize("age_band", ["3-5", "6-8", "9-10", "11-13"])
def test_math_workbook_generates_valid_pages_and_answer_key(tmp_path, age_band):
    target = create_math_workbook_plan(tmp_path / "math.json", age_band=age_band, pages=8)
    plan = json.loads(target.read_text(encoding="utf-8"))
    assert plan["category"] == "educational"
    assert len(plan["pages"]) == 8
    assert len(plan["companion_edition"]["pages"]) == 8
    assert plan["content_validation"]["question_count"] == 48
    questions = [q for page in plan["pages"] for q in page["questions"]]
    answers = [a for page in plan["companion_edition"]["pages"] for a in page["answers"]]
    assert [q["question_id"] for q in questions] == [a["question_id"] for a in answers]
    assert all(isinstance(a["answer"], int) for a in answers)


def test_math_workbook_rejects_multiplication_for_preschool(tmp_path):
    with pytest.raises(ValueError, match="not suitable"):
        create_math_workbook_plan(tmp_path / "bad.json", age_band="3-5", operations=["multiplication"])


def test_math_workbook_rejects_too_few_pages(tmp_path):
    with pytest.raises(ValueError, match="at least 8"):
        create_math_workbook_plan(tmp_path / "bad.json", pages=7)


def test_division_problems_have_whole_number_answers(tmp_path):
    target = create_math_workbook_plan(
        tmp_path / "division.json", age_band="11-13", pages=8, operations=["division"]
    )
    plan = json.loads(target.read_text(encoding="utf-8"))
    for page in plan["pages"]:
        assert all("÷" in question["prompt"] for question in page["questions"])
    for page in plan["companion_edition"]["pages"]:
        assert all(isinstance(answer["answer"], int) for answer in page["answers"])
