from __future__ import annotations

import json

from pypdf import PdfReader

from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.layout_renderer import render_book_pdfs
from brightsprout.book_types import BookPlanError, validate_book_plan


def test_early_addition_includes_countable_mango_models(tmp_path):
    path = create_math_workbook_plan(
        tmp_path / "mango-maths.json", age_band="3-5", pages=8,
        operations=["addition"],
    )
    plan = json.loads(path.read_text(encoding="utf-8"))
    models = [
        question["visual_model"]
        for page in plan["pages"]
        for question in page["questions"]
    ]
    assert len(models) == 48
    assert all(model["object"] == "mango" for model in models)
    assert all(model["left_count"] >= 0 and model["right_count"] >= 0 for model in models)


def test_visual_maths_models_are_drawn_in_review_pdf(tmp_path):
    path = create_math_workbook_plan(
        tmp_path / "mango-maths.json", age_band="3-5", pages=8,
        operations=["addition"],
    )
    pdf_path = render_book_pdfs(path, tmp_path / "rendered")[0]
    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) == 8
    # Mangoes are vector artwork, so they are part of the page drawing operators.
    page_stream = b" ".join(page.get_contents().get_data() for page in reader.pages)
    assert b" m " in page_stream and b" c" in page_stream


def test_support_materials_are_printed_and_validated(tmp_path):
    plan = {
        "schema_version": 1, "book_id": "garden-club", "title": "Garden Club",
        "category": "activity", "age_range": {"min_age": 6, "max_age": 8},
        "trim_size": "A5",
        "pages": [
            {
                "page_id": f"page-{number:03d}", "heading": "Plant detectives",
                "instruction": "Sort the picture cards by what plants need.",
                "support_materials": [{"name": "Plant picture cards"}, "Sorting mat"],
            }
            for number in range(1, 13)
        ],
    }
    validate_book_plan(plan)
    path = tmp_path / "garden.json"
    path.write_text(json.dumps(plan), encoding="utf-8")
    pdf_path = render_book_pdfs(path, tmp_path / "rendered")[0]
    text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf_path)).pages)
    assert "You will need" in text
    assert "Plant picture cards" in text
    assert "Sorting mat" in text


def test_invalid_support_materials_are_rejected():
    plan = {
        "schema_version": 1, "book_id": "bad-materials", "title": "Bad Materials",
        "category": "activity", "age_range": {"min_age": 6, "max_age": 8},
        "pages": [
            {"page_id": f"page-{number:03d}", "support_materials": [{"label": "No name"}]}
            for number in range(1, 13)
        ],
    }
    try:
        validate_book_plan(plan)
    except BookPlanError as exc:
        assert "require a non-empty name" in str(exc)
    else:
        raise AssertionError("Invalid support material should fail validation")
