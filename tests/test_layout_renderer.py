from __future__ import annotations

from pathlib import Path

import pytest
from pypdf import PdfReader

from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.layout_renderer import LayoutError, render_book_pdfs


def test_math_workbook_renders_interior_and_matching_answer_pdf(tmp_path: Path):
    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    outputs = render_book_pdfs(plan, tmp_path / "pdfs")
    assert len(outputs) == 2
    assert len(PdfReader(str(outputs[0])).pages) == 8
    assert len(PdfReader(str(outputs[1])).pages) == 8


def test_puzzle_book_renders_all_puzzle_and_answer_pages(tmp_path: Path):
    plan = create_puzzle_book_plan(tmp_path / "puzzles.json", pages=12)
    outputs = render_book_pdfs(plan, tmp_path / "pdfs")
    assert len(outputs) == 2
    assert len(PdfReader(str(outputs[0])).pages) == 12
    assert len(PdfReader(str(outputs[1])).pages) == 12


def test_storybook_pdf_marks_missing_illustrations_as_placeholders(tmp_path: Path):
    plan = create_storybook_plan(
        tmp_path / "story.json", "River Friends", "Mina", "Toto",
        "a green river valley", "6-8", 18,
    )
    outputs = render_book_pdfs(plan, tmp_path / "pdfs")
    assert len(outputs) == 1
    reader = PdfReader(str(outputs[0]))
    assert len(reader.pages) == 18
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "ILLUSTRATION PLACEHOLDER" in text
    assert "NOT FINAL" in " ".join(text.split())


def test_pdf_renderer_rejects_content_that_does_not_fit(tmp_path: Path):
    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    import json
    data = json.loads(plan.read_text(encoding="utf-8"))
    data["pages"][0]["instruction"] = "Too much text. " * 3000
    plan.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(LayoutError):
        render_book_pdfs(plan, tmp_path / "pdfs")
