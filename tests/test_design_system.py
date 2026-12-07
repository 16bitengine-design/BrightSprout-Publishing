from __future__ import annotations

import json
from pathlib import Path

import pytest
from pypdf import PdfReader

from brightsprout.design_system import THEMES, render_cover_pdf, resolve_design
from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.specialty_books import create_early_learning_plan
from brightsprout.layout_renderer import render_book_pdfs


@pytest.mark.parametrize("theme", list(THEMES))
def test_all_named_themes_resolve_to_complete_palette(theme: str):
    design = resolve_design({
        "design_theme": theme,
        "age_range": {"min_age": 6, "max_age": 8},
    })
    assert set(design["palette"]) == {
        "primary", "secondary", "accent", "paper", "ink", "muted", "panel"
    }
    assert design["type"]["body"] > 0


def test_typography_scale_changes_for_younger_readers():
    preschool = resolve_design({
        "age_range": {"min_age": 3, "max_age": 5}
    })
    older = resolve_design({
        "age_range": {"min_age": 11, "max_age": 13}
    })
    assert preschool["type"]["body"] > older["type"]["body"]


def test_unknown_theme_is_rejected(tmp_path: Path):
    plan = create_early_learning_plan(tmp_path / "early.json")
    data = json.loads(plan.read_text(encoding="utf-8"))
    data["design_theme"] = "unregistered_theme"
    plan.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown design_theme"):
        render_book_pdfs(plan, tmp_path / "pdfs")


def test_cover_proof_has_metadata_artwork_zone_and_branding(tmp_path: Path):
    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    data = json.loads(plan.read_text(encoding="utf-8"))
    data.update({
        "subtitle": "Build confidence one step at a time",
        "design_theme": "ocean",
    })
    plan.write_text(json.dumps(data), encoding="utf-8")
    output = render_cover_pdf(plan, tmp_path / "cover.pdf")
    reader = PdfReader(str(output))
    assert len(reader.pages) == 1
    extracted = reader.pages[0].extract_text()
    assert "Maths Skills Builder" in extracted
    assert "FINAL COVER ILLUSTRATION AREA" in extracted
    assert "BRIGHTSPROUT PUBLISHING" in extracted
    assert "AGES 6-8" in extracted


def test_selected_theme_applies_to_interior_and_cover(tmp_path: Path):
    plan = create_early_learning_plan(tmp_path / "early.json")
    data = json.loads(plan.read_text(encoding="utf-8"))
    data["design_theme"] = "woodland"
    plan.write_text(json.dumps(data), encoding="utf-8")
    interior = render_book_pdfs(plan, tmp_path / "interior")
    cover = render_cover_pdf(plan, tmp_path / "cover.pdf")
    assert len(PdfReader(str(interior[0])).pages) == 8
    assert len(PdfReader(str(cover)).pages) == 1


def test_pdf_uses_embedded_brightsprout_font_family(tmp_path: Path):
    plan = create_early_learning_plan(tmp_path / "font-check.json")
    output = render_book_pdfs(plan, tmp_path / "font-pdfs")[0]
    page = PdfReader(str(output)).pages[0]
    visible_text_fonts = []

    def collect_used_fonts(text, _cm, _tm, font_dict, _font_size):
        if text and text.strip() and font_dict:
            visible_text_fonts.append(str(font_dict.get("/BaseFont", "")))

    page.extract_text(visitor_text=collect_used_fonts)
    assert visible_text_fonts, "The rendered page should contain visible text"
    assert any("Nunito" in name or "Fredoka" in name for name in visible_text_fonts)
    assert not any("Helvetica" in name for name in visible_text_fonts), visible_text_fonts



def test_cover_proof_embeds_supplied_cover_artwork(tmp_path: Path):
    from PIL import Image

    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    data = json.loads(plan.read_text(encoding="utf-8"))
    artwork = tmp_path / "cover-art.png"
    Image.new("RGB", (900, 1200), "#E87962").save(artwork)
    data["cover_artwork_path"] = artwork.name
    plan.write_text(json.dumps(data), encoding="utf-8")

    output = render_cover_pdf(plan, tmp_path / "cover-with-art.pdf")
    page = PdfReader(str(output)).pages[0]
    assert len(page.images) >= 1
    assert "FINAL COVER ILLUSTRATION AREA" not in (page.extract_text() or "")


def test_all_theme_body_and_muted_colours_meet_wcag_contrast():
    from brightsprout.design_system import contrast_ratio

    for palette in THEMES.values():
        assert contrast_ratio(palette["ink"], palette["paper"]) >= 4.5
        assert contrast_ratio(palette["muted"], palette["paper"]) >= 4.5


def test_design_exposes_consistent_age_appropriate_spacing_roles():
    design = resolve_design({"age_range": {"min_age": 6, "max_age": 8}})
    assert design["type"]["caption"] >= 9
    assert design["type"]["footer"] == 7
    assert design["type"]["paragraph_gap"] > 0
    assert design["type"]["section_gap"] > 0


def test_every_design_theme_uses_a_pure_white_page_background():
    for palette in THEMES.values():
        assert palette["paper"] == "#FFFFFF"


def test_interior_pdf_declares_white_page_background(tmp_path: Path):
    plan = create_early_learning_plan(tmp_path / "white-page.json")
    output = render_book_pdfs(plan, tmp_path / "white-page-pdfs")[0]
    page = PdfReader(str(output)).pages[0]
    content = page.get_contents().get_data()
    # ReportLab's white fill is encoded as RGB 1 1 1 before the full-page rectangle.
    assert b"1 1 1 rg" in content
    assert b" re f" in content


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", "An Extremely Long Cover Title " * 30,
         "Cover title is too long"),
        ("subtitle", "A subtitle that keeps going " * 40,
         "Cover subtitle is too long"),
    ],
)
def test_cover_renderer_rejects_copy_that_cannot_fit_without_overlap(
    tmp_path: Path, field: str, value: str, message: str,
):
    plan = create_math_workbook_plan(tmp_path / f"long-{field}.json", pages=8)
    data = json.loads(plan.read_text(encoding="utf-8"))
    data[field] = value
    plan.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        render_cover_pdf(plan, tmp_path / f"long-{field}.pdf")
