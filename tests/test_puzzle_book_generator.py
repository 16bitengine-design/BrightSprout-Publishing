from __future__ import annotations

import json
import pytest

from brightsprout.generators.puzzle_books import create_puzzle_book_plan


@pytest.mark.parametrize("age_band", ["3-5", "6-8", "9-10", "11-13"])
def test_puzzle_book_has_matching_answer_key(tmp_path, age_band):
    path = create_puzzle_book_plan(tmp_path / "puzzles.json", age_band=age_band, pages=12)
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["category"] == "puzzle"
    assert len(plan["pages"]) == len(plan["companion_edition"]["pages"]) == 12
    puzzles = [p for page in plan["pages"] for p in page["puzzles"]]
    answers = [a for page in plan["companion_edition"]["pages"] for a in page["answers"]]
    assert len(puzzles) == len(answers) == 48
    assert [p["puzzle_id"] for p in puzzles] == [a["puzzle_id"] for a in answers]
    assert all(a["answer"] not in (None, "") for a in answers)
    assert plan["content_validation"]["free_drawing_tasks"] is False


def test_puzzle_book_rejects_too_few_pages(tmp_path):
    with pytest.raises(ValueError, match="at least 12"):
        create_puzzle_book_plan(tmp_path / "bad.json", pages=11)


def test_puzzle_book_rejects_age_inappropriate_type(tmp_path):
    with pytest.raises(ValueError, match="not suitable"):
        create_puzzle_book_plan(tmp_path / "bad.json", age_band="3-5", puzzle_types=["logic_equation"])


def test_every_generated_puzzle_has_explanation(tmp_path):
    path = create_puzzle_book_plan(tmp_path / "puzzles.json", age_band="11-13")
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert all(answer["explanation"] for page in plan["companion_edition"]["pages"] for answer in page["answers"])
