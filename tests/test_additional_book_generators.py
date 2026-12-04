from __future__ import annotations

import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from brightsprout.generators.additional_books import (
    create_activity_book_plan,
    create_fairy_tale_plan,
    create_reading_comprehension_plan,
    create_picture_book_plan,
    create_beginner_reader_plan,
    create_chapter_book_plan,
    create_life_skills_plan,
    create_poetry_book_plan,
)
from brightsprout.layout_renderer import render_book_pdfs
from brightsprout.book_types import BookPlanError, validate_book_plan


@pytest.mark.parametrize(
    "generator,category,page_count,pdf_count",
    [
        (create_picture_book_plan, "picture_book", 12, 1),
        (create_beginner_reader_plan, "beginner_reader", 8, 1),
        (create_chapter_book_plan, "chapter_book", 24, 1),
        (create_poetry_book_plan, "poetry_rhymes", 12, 1),
        (create_life_skills_plan, "life_skills", 8, 2),
        (create_activity_book_plan, "activity", 12, 2),
    ],
)
def test_additional_generators_render_category_specific_pdfs(
    tmp_path: Path, generator, category: str, page_count: int, pdf_count: int
):
    plan_path = generator(tmp_path / f"{category}.json")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["category"] == category
    assert len(plan["pages"]) == page_count
    assert all(page.get("page_id") for page in plan["pages"])

    pdfs = render_book_pdfs(plan_path, tmp_path / "pdfs")
    assert len(pdfs) == pdf_count
    assert len(PdfReader(str(pdfs[0])).pages) == page_count
    extracted = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdfs[0])).pages)
    assert " ".join(plan["title"].split()) in " ".join(extracted.split())
    assert any(word in extracted.lower() for word in {
        "feather", "kite", "map", "morning", "help", "observation"
    })


def test_life_skills_and_activity_answer_guides_match_questions(tmp_path: Path):
    for generator in (create_life_skills_plan, create_activity_book_plan):
        plan = json.loads(generator(tmp_path / f"{generator.__name__}.json").read_text(encoding="utf-8"))
        question_ids = {page["question_id"] for page in plan["pages"]}
        answer_ids = {
            answer["question_id"]
            for page in plan["companion_edition"]["pages"]
            for answer in page["answers"]
        }
        assert question_ids == answer_ids


def test_activity_matching_answers_are_present_in_the_options(tmp_path: Path):
    plan = json.loads(create_activity_book_plan(tmp_path / "activity.json").read_text(encoding="utf-8"))
    for page, answer_page in zip(plan["pages"], plan["companion_edition"]["pages"]):
        options = set(page["options"])
        answers = answer_page["answers"][0]["answers"]
        assert set(answers).issubset(options)


def test_new_generators_reject_short_page_counts_and_wrong_age_bands(tmp_path: Path):
    with pytest.raises(ValueError):
        create_chapter_book_plan(tmp_path / "short.json", pages=12)
    with pytest.raises(ValueError):
        create_beginner_reader_plan(tmp_path / "wrong-age.json", age_band="11-13")
    with pytest.raises(ValueError):
        create_activity_book_plan(tmp_path / "short-activity.json", pages=8)



def test_validator_rejects_missing_companion_answers(tmp_path: Path):
    plan = json.loads(create_life_skills_plan(tmp_path / "life.json").read_text(encoding="utf-8"))
    plan["companion_edition"]["pages"][0]["answers"] = []
    with pytest.raises(BookPlanError, match="does not match reader questions"):
        validate_book_plan(plan)


def test_validator_rejects_duplicate_companion_page_ids(tmp_path: Path):
    plan = json.loads(create_activity_book_plan(tmp_path / "activity.json").read_text(encoding="utf-8"))
    plan["companion_edition"]["pages"][1]["page_id"] = plan["companion_edition"]["pages"][0]["page_id"]
    with pytest.raises(BookPlanError, match="Companion page_id values must be unique"):
        validate_book_plan(plan)



def test_picture_book_supports_toddler_age_band(tmp_path: Path):
    plan = json.loads(
        create_picture_book_plan(tmp_path / "picture.json", age_band="0-2", pages=12)
        .read_text(encoding="utf-8")
    )
    assert plan["category"] == "picture_book"
    assert plan["age_range"] == {"min_age": 0, "max_age": 2}
    assert plan["picture_book_design"]["illustration_density"] == "high"



@pytest.mark.parametrize(
    "generator,limit",
    [
        (create_beginner_reader_plan, 9),
        (create_chapter_book_plan, 25),
        (create_poetry_book_plan, 13),
        (create_life_skills_plan, 9),
        (create_activity_book_plan, 13),
    ],
)
def test_generators_reject_page_counts_that_would_repeat_templates(tmp_path: Path, generator, limit: int):
    with pytest.raises(ValueError, match="at most"):
        generator(tmp_path / f"too-many-{generator.__name__}.json", pages=limit)



def test_fairy_tale_generator_preserves_complete_long_form_story_and_beats(tmp_path: Path):
    path = create_fairy_tale_plan(tmp_path / "folktale.json", age_band="5-7", pages=36)
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["category"] == "fairy_tale_folktale"
    assert len(plan["pages"]) >= 36
    assert set(plan["story_beats"]).issubset({page["story_beat"] for page in plan["pages"]})
    assert plan["pricing_ugx"]["original"] > 8000
    assert plan["pricing_ugx"]["solution"] > 10000
    pdfs = render_book_pdfs(path, tmp_path / "folktale-pdfs")
    assert len(PdfReader(str(pdfs[0])).pages) == len(plan["pages"])


def test_fairy_tale_generator_rejects_short_versions(tmp_path: Path):
    with pytest.raises(ValueError, match="at least 36 pages"):
        create_fairy_tale_plan(tmp_path / "short-folktale.json", pages=35)



def test_reading_comprehension_has_passages_questions_and_matched_answers(tmp_path: Path):
    path = create_reading_comprehension_plan(tmp_path / "reading.json", age_band="6-8", pages=8)
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["category"] == "educational"
    assert plan["subject"] == "literacy"
    assert all(page.get("passage") and len(page["questions"]) == 3 for page in plan["pages"])
    question_ids = {
        question["question_id"]
        for page in plan["pages"]
        for question in page["questions"]
    }
    answer_ids = {
        answer["question_id"]
        for page in plan["companion_edition"]["pages"]
        for answer in page["answers"]
    }
    assert question_ids == answer_ids
    pdfs = render_book_pdfs(path, tmp_path / "reading-pdfs")
    assert len(pdfs) == 2
    reader_text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdfs[0])).pages)
    answer_text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdfs[1])).pages)
    assert "The School Garden" in reader_text
    assert "Amina" in reader_text
    assert "Wooden supports" in answer_text


def test_reading_comprehension_rejects_unsupported_age_and_repeated_passages(tmp_path: Path):
    with pytest.raises(ValueError):
        create_reading_comprehension_plan(tmp_path / "older.json", age_band="11-13")
    with pytest.raises(ValueError, match="at most"):
        create_reading_comprehension_plan(tmp_path / "repeat.json", pages=9)
