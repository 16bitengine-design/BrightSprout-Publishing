from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from brightsprout.generators.specialty_books import (
    create_comic_plan,
    create_early_learning_plan,
    create_reference_book_plan,
    create_stem_plan,
)
from brightsprout.layout_renderer import render_book_pdfs


@pytest.mark.parametrize(
    "generator,category,pages,companions",
    [
        (create_early_learning_plan, "early_learning", 8, 2),
        (create_reference_book_plan, "knowledge_reference", 12, 1),
        (create_stem_plan, "stem_exploration", 8, 1),
        (create_comic_plan, "comic", 8, 1),
    ],
)
def test_specialist_generators_create_valid_plans_and_review_pdfs(
    tmp_path: Path, generator, category: str, pages: int, companions: int
):
    plan_path = generator(tmp_path / f"{category}.json", pages=pages)
    import json
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    assert plan["category"] == category
    assert len(plan["pages"]) == pages
    assert all(page.get("page_id") for page in plan["pages"])
    pdfs = render_book_pdfs(plan_path, tmp_path / "pdfs")
    assert len(pdfs) == companions
    assert len(PdfReader(str(pdfs[0])).pages) == pages


def test_early_learning_uses_selection_and_has_complete_answer_guide(tmp_path: Path):
    path = create_early_learning_plan(tmp_path / "early.json")
    import json
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert all(page["child_action"] == "circle_or_select_one_answer" for page in plan["pages"])
    questions = {page["question_id"] for page in plan["pages"]}
    answers = {answer["question_id"] for page in plan["companion_edition"]["pages"] for answer in page["answers"]}
    assert questions == answers


def test_stem_activities_have_explicit_supervision_and_safety(tmp_path: Path):
    path = create_stem_plan(tmp_path / "stem.json")
    import json
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["safety_policy"]["adult_supervision_required"] is True
    assert all(page["adult_supervision_required"] and page["safety"] for page in plan["pages"])


def test_reference_book_flags_fact_checking_and_sources(tmp_path: Path):
    path = create_reference_book_plan(tmp_path / "reference.json")
    import json
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert plan["content_status"] == "starter_fact_bank_requires_source_verification"
    assert any("bibliography" in item for item in plan["editorial_requirements"])


def test_comic_pages_have_multiple_panels_and_art_placeholders(tmp_path: Path):
    path = create_comic_plan(tmp_path / "comic.json")
    import json
    plan = json.loads(path.read_text(encoding="utf-8"))
    assert all(len(page["panels"]) >= 2 for page in plan["pages"])
    pdfs = render_book_pdfs(path, tmp_path / "pdfs")
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdfs[0])).pages)
    assert "ART PLACEHOLDER" in text


def test_generators_reject_unsupported_age_bands(tmp_path: Path):
    with pytest.raises(ValueError):
        create_early_learning_plan(tmp_path / "early.json", age_band="11-13")
    with pytest.raises(ValueError):
        create_stem_plan(tmp_path / "stem.json", age_band="3-5")



@pytest.mark.parametrize(
    "generator,limit",
    [
        (create_early_learning_plan, 9),
        (create_reference_book_plan, 13),
        (create_stem_plan, 9),
        (create_comic_plan, 9),
    ],
)
def test_specialist_generators_reject_repeated_template_content(tmp_path: Path, generator, limit: int):
    with pytest.raises(ValueError, match="at most"):
        generator(tmp_path / f"too-many-{generator.__name__}.json", pages=limit)
