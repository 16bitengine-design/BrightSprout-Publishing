from __future__ import annotations

from pathlib import Path
import json

import pytest
from pypdf import PdfReader

from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.generators.specialty_books import create_comic_plan
from brightsprout.layout_renderer import LayoutError, render_book_pdfs


def assert_no_internal_development_labels(pdf_paths):
    """Development workflow labels must never leak into customer-facing books."""
    for pdf_path in pdf_paths:
        reader = PdfReader(str(pdf_path))
        extracted = " ".join((page.extract_text() or "") for page in reader.pages)
        assert "Continuous Integration" not in extracted
        assert "continuous integration" not in extracted.lower()
        assert not __import__("re").search(r"\bCI\b", extracted)


def test_math_workbook_renders_interior_and_matching_answer_pdf(tmp_path: Path):
    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    outputs = render_book_pdfs(plan, tmp_path / "pdfs")
    assert len(outputs) == 2
    assert len(PdfReader(str(outputs[0])).pages) == 8
    assert len(PdfReader(str(outputs[1])).pages) == 8
    assert_no_internal_development_labels(outputs)


def test_puzzle_book_renders_all_puzzle_and_answer_pages(tmp_path: Path):
    plan = create_puzzle_book_plan(tmp_path / "puzzles.json", pages=12)
    outputs = render_book_pdfs(plan, tmp_path / "pdfs")
    assert len(outputs) == 2
    assert len(PdfReader(str(outputs[0])).pages) == 12
    assert len(PdfReader(str(outputs[1])).pages) == 12
    assert_no_internal_development_labels(outputs)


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
    assert_no_internal_development_labels(outputs)


def test_pdf_renderer_rejects_content_that_does_not_fit(tmp_path: Path):
    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    import json
    data = json.loads(plan.read_text(encoding="utf-8"))
    data["pages"][0]["instruction"] = "Too much text. " * 3000
    plan.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(LayoutError):
        render_book_pdfs(plan, tmp_path / "pdfs")



def test_every_interior_page_has_brand_at_lower_right(tmp_path: Path):
    plan = create_storybook_plan(
        tmp_path / "branded-story.json", "River Friends", "Mina", "Toto",
        "a green river valley", "6-8", 18,
    )
    outputs = render_book_pdfs(plan, tmp_path / "branded-pdfs")
    reader = PdfReader(str(outputs[0]))
    assert len(reader.pages) == 18

    for page in reader.pages:
        page_width = float(page.mediabox.width)
        brand_positions = []

        def collect_brand(text, _cm, tm, _font_dict, _font_size):
            if "BrightSprout Publishing" in text:
                brand_positions.append((float(tm[4]), float(tm[5])))

        page.extract_text(visitor_text=collect_brand)
        assert brand_positions, "Every interior page must carry the BrightSprout brand"
        x, y = brand_positions[0]
        assert x > page_width * 0.55, "Brand must sit in the lower-right area"
        assert y < 80, "Brand must sit in the footer area"

def test_visual_maths_uses_embedded_brightsprout_font_not_helvetica(tmp_path: Path):
    plan = create_math_workbook_plan(
        tmp_path / "visual-maths.json", pages=8, age_band="6-8"
    )
    import json
    data = json.loads(plan.read_text(encoding="utf-8"))
    data["design_theme"] = "ocean"
    visual_questions = [
        question
        for page in data["pages"]
        for question in page.get("questions", [])
        if question.get("visual_model", {}).get("kind") == "countable_objects"
    ]
    assert visual_questions, "The age-banded maths plan should include countable visual models"
    output = render_book_pdfs(plan, tmp_path / "visual-maths-pdfs")[0]
    reader = PdfReader(str(output))
    used_fonts = set()
    for page in reader.pages:
        def collect_fonts(text, _cm, _tm, font_dict, _font_size):
            if text and text.strip() and font_dict:
                used_fonts.add(str(font_dict.get("/BaseFont", "")))
        page.extract_text(visitor_text=collect_fonts)
    assert any("Nunito" in name or "Fredoka" in name for name in used_fonts)
    assert not any("Helvetica" in name for name in used_fonts), used_fonts

def test_comic_renderer_embeds_each_panel_artwork_separately(tmp_path: Path):
    import json
    from PIL import Image

    plan_path = create_comic_plan(
        tmp_path / "comic.json", title="Brightpath Crew", age_band="6-8", pages=8,
        variation_seed=0,
    )
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    for page_index, page in enumerate(data["pages"]):
        for panel_index, panel in enumerate(page["panels"]):
            artwork = tmp_path / f"panel-{page_index}-{panel_index}.png"
            # Distinct source files make PDF resource deduplication irrelevant to
            # this test: each panel must have its own embedded illustration.
            Image.new(
                "RGB", (900, 600),
                (["#E87962", "#4C9F9A", "#E6B85C"][panel_index]),
            ).save(artwork)
            panel["illustration_path"] = artwork.name
    plan_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    output = render_book_pdfs(plan_path, tmp_path / "comic-pdfs")[0]
    reader = PdfReader(str(output))
    assert len(reader.pages) == 8
    first_page = reader.pages[0]
    assert len(first_page.images) >= 3
    # PDF text extraction may insert line breaks where the dialogue wraps.
    # Compare normalized whitespace so this checks the words, not extractor layout.
    page_text = " ".join((first_page.extract_text() or "").split())
    assert all(
        " ".join(panel["dialogue"].split()) in page_text
        for panel in data["pages"][0]["panels"]
    )


def test_comic_renderer_rejects_incomplete_panel_artwork(tmp_path: Path):
    import json
    from PIL import Image

    plan_path = create_comic_plan(
        tmp_path / "partial-comic.json", title="Brightpath Crew", age_band="6-8", pages=8,
    )
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    artwork = tmp_path / "one-panel.png"
    Image.new("RGB", (900, 600), "#E87962").save(artwork)
    data["pages"][0]["panels"][0]["illustration_path"] = artwork.name
    plan_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(LayoutError, match="artwork must be supplied for every panel or none"):
        render_book_pdfs(plan_path, tmp_path / "partial-comic-pdfs")



def test_early_learning_options_render_as_separate_visual_choice_cards(tmp_path: Path):
    import json
    from brightsprout.generators.specialty_books import create_early_learning_plan

    plan_path = create_early_learning_plan(tmp_path / "choice-cards.json")
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    page_with_options = next(page for page in data["pages"] if page.get("options"))
    expected_options = [str(option) for option in page_with_options["options"]]
    output = render_book_pdfs(plan_path, tmp_path / "choice-card-pdfs")[0]
    reader = PdfReader(str(output))
    page_index = data["pages"].index(page_with_options)
    page = reader.pages[page_index]
    extracted = page.extract_text() or ""
    assert all(option in extracted for option in expected_options)
    # Rounded card corners are drawn with cubic Bezier path operators.
    assert b" c" in page.get_contents().get_data()


def test_chapter_page_rejects_story_that_would_suppress_its_illustration(monkeypatch):
    from io import BytesIO
    from reportlab.lib.pagesizes import A5
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    import brightsprout.layout_renderer as renderer

    # Simulate a valid story paragraph that leaves less than the minimum
    # 28 mm illustration area. The renderer must fail instead of omitting art.
    monkeypatch.setattr(renderer, "_paragraph", lambda _pdf, _text, _x, top, *_args: top - 130 * mm)
    pdf = canvas.Canvas(BytesIO(), pagesize=A5)
    page = {
        "page_id": "chapter-crowded-02",
        "story_text": "A complete story paragraph.",
        "illustration_brief": "A child follows a safe garden path.",
    }

    with pytest.raises(LayoutError, match="not enough room for the illustration"):
        renderer._draw_page(
            pdf, {"category": "chapter_book", "title": "The Garden Path"},
            page, 2, 8, A5,
        )


def test_visual_maths_scales_twenty_objects_to_stay_inside_content_width(tmp_path: Path, monkeypatch):
    import brightsprout.layout_renderer as renderer

    drawn = []

    def capture_mango(_pdf, x, _y, size):
        drawn.append((x, size))

    class RecordingCanvas:
        def setFillColor(self, _colour):
            pass

        def setFont(self, *_args):
            pass

        def drawString(self, x, *_args):
            drawn.append((x, 0))

    monkeypatch.setattr(renderer, "_draw_mango", capture_mango)
    start_x = 12.0
    # Twenty minimum-printable objects plus operator and spacing need a
    # realistic content width; 100pt cannot physically accommodate them.
    max_width = 220.0
    renderer._draw_visual_model(
        RecordingCanvas(),
        {"kind": "countable_objects", "object": "mango",
         "left_count": 10, "right_count": 10, "operation": "addition"},
        start_x, 300.0, max_width, "BrightSproutSans-Bold",
        renderer.colors.HexColor("#174C3C"),
    )

    mangoes = [entry for entry in drawn if entry[1] > 0]
    assert len(mangoes) == 20
    assert max(x + size for x, size in mangoes) <= start_x + max_width


def test_life_skills_instruction_is_rendered_once(tmp_path: Path):
    from brightsprout.generators.additional_books import create_life_skills_plan

    plan = create_life_skills_plan(
        tmp_path / "life-skills.json", pages=8, age_band="6-8"
    )
    output = render_book_pdfs(plan, tmp_path / "life-skills-pdfs")[0]
    reader = PdfReader(str(output))
    first_page_text = reader.pages[0].extract_text() or ""
    assert first_page_text.count("Choose the safest and kindest response.") == 1


def test_activity_instruction_is_rendered_once(tmp_path: Path):
    from brightsprout.generators.additional_books import create_activity_book_plan

    plan = create_activity_book_plan(
        tmp_path / "activities.json", pages=12, age_band="6-8"
    )
    output = render_book_pdfs(plan, tmp_path / "activity-pdfs")[0]
    reader = PdfReader(str(output))
    first_page_text = reader.pages[0].extract_text() or ""
    plan_data = json.loads(Path(plan).read_text(encoding="utf-8"))
    instruction = plan_data["pages"][0]["instruction"]
    assert first_page_text.count(instruction) == 1



def test_comic_renderer_rejects_dialogue_that_cannot_fit_inside_its_panel(tmp_path: Path):
    from PIL import Image

    plan_path = create_comic_plan(
        tmp_path / "crowded-comic.json", title="Brightpath Crew", age_band="6-8", pages=8,
    )
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    artwork = tmp_path / "panel-art.png"
    Image.new("RGB", (900, 600), "#4C9F9A").save(artwork)
    for page in data["pages"]:
        for panel in page["panels"]:
            panel["illustration_path"] = artwork.name
    data["pages"][0]["panels"][0]["dialogue"] = "A very long line of dialogue. " * 500
    plan_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(LayoutError, match="Page content exceeds the available space"):
        render_book_pdfs(plan_path, tmp_path / "crowded-comic-pdfs")


def test_renderer_rejects_artwork_path_that_escapes_plan_directory(tmp_path: Path):
    from io import BytesIO
    from reportlab.lib.pagesizes import A5
    from reportlab.pdfgen import canvas
    import brightsprout.layout_renderer as renderer

    outside = tmp_path / "outside.png"
    from PIL import Image
    Image.new("RGB", (100, 100), "#4C9F9A").save(outside)
    plan_dir = tmp_path / "plan"
    plan_dir.mkdir()
    pdf = canvas.Canvas(BytesIO(), pagesize=A5)

    with pytest.raises(LayoutError, match="artwork path escapes the plan directory"):
        renderer._draw_attached_artwork(
            pdf, {"_asset_base_dir": str(plan_dir)},
            {"page_id": "unsafe-art", "artwork_path": "../outside.png"},
            10, 10, 100, 100,
        )


def test_renderer_rejects_artwork_symlink_that_escapes_plan_directory(tmp_path):
    from io import BytesIO
    from reportlab.lib.pagesizes import A5
    from reportlab.pdfgen import canvas
    from PIL import Image
    import brightsprout.layout_renderer as renderer

    outside = tmp_path / "outside"
    outside.mkdir()
    Image.new("RGB", (1200, 1600), "#4C9F9A").save(outside / "hidden.png")
    plan_dir = tmp_path / "plan"
    plan_dir.mkdir()
    (plan_dir / "linked-assets").symlink_to(outside, target_is_directory=True)
    pdf = canvas.Canvas(BytesIO(), pagesize=A5)

    with pytest.raises(LayoutError, match="artwork path escapes the plan directory"):
        renderer._draw_attached_artwork(
            pdf, {"_asset_base_dir": str(plan_dir)},
            {"page_id": "symlink-art", "artwork_path": "linked-assets/hidden.png"},
            10, 10, 100, 100,
        )


def test_artwork_required_mode_blocks_storybook_with_missing_illustrations(tmp_path: Path):
    plan = create_storybook_plan(
        tmp_path / "strict-story.json", "River Friends", "Mina", "Toto",
        "a green river valley", "6-8", 18,
    )

    with pytest.raises(LayoutError, match="Production PDF blocked by artwork preflight"):
        render_book_pdfs(
            plan, tmp_path / "strict-story-pdfs", require_artwork=True,
        )


def test_artwork_required_mode_blocks_comic_with_missing_panel_artwork(tmp_path: Path):
    plan = create_comic_plan(
        tmp_path / "strict-comic.json", title="Brightpath Crew",
        age_band="6-8", pages=8, variation_seed=0,
    )

    with pytest.raises(LayoutError, match="Production PDF blocked by artwork preflight"):
        render_book_pdfs(
            plan, tmp_path / "strict-comic-pdfs", require_artwork=True,
        )


def test_artwork_required_mode_allows_books_without_required_illustrations(tmp_path: Path):
    plan = create_math_workbook_plan(
        tmp_path / "strict-maths.json", pages=8,
    )

    outputs = render_book_pdfs(
        plan, tmp_path / "strict-maths-pdfs", require_artwork=True,
    )
    assert len(outputs) == 2
    assert all(path.is_file() for path in outputs)
