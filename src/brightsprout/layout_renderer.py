"""Draft PDF interiors for general-purpose BrightSprout book plans.

This renderer creates review proofs from structured plans. It does not invent
missing illustrations or certify a book as commercially print-ready.
"""
from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A5, A6, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph

from brightsprout.book_types import load_and_validate_book_plan
from brightsprout.design_system import BRAND_NAME, resolve_design

PAGE_SIZES = {"A4": A4, "A5": A5, "A6": A6, "US_LETTER": LETTER}


class LayoutError(ValueError):
    """Raised when planned page content cannot fit its selected page template."""


def _safe(value: Any) -> str:
    text = str(value if value is not None else "")
    substitutions = {
        "●": "(circle)", "○": "(open circle)", "▲": "(triangle)",
        "★": "(star)", "■": "(square)", "×": "x", "÷": "/",
        "−": "-", "—": "-", "–": "-", "…": "...",
        "’": "'", "“": '"', "”": '"',
    }
    for source, replacement in substitutions.items():
        text = text.replace(source, replacement)
    return html.escape(text).replace("\n", "<br/>")


def _page_size(plan: dict[str, Any]) -> tuple[float, float]:
    trim = plan.get("trim_size", "A5")
    if trim == "CUSTOM":
        dimensions = plan.get("custom_trim_mm", {})
        try:
            width, height = float(dimensions["width"]), float(dimensions["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise LayoutError("CUSTOM trim requires numeric width and height in custom_trim_mm") from exc
        if not (80 <= width <= 350 and 100 <= height <= 450):
            raise LayoutError("Custom trim dimensions are outside supported print bounds")
        return width * mm, height * mm
    try:
        return PAGE_SIZES[trim]
    except KeyError as exc:
        raise LayoutError(f"Unsupported trim size: {trim}") from exc


def _paragraph(pdf: canvas.Canvas, text: Any, x: float, top: float, width: float,
               style: ParagraphStyle, max_height: float) -> float:
    paragraph = Paragraph(_safe(text), style)
    actual_width, actual_height = paragraph.wrap(width, max_height)
    if actual_height > max_height:
        raise LayoutError("Page content exceeds the available space; split or edit the planned content")
    paragraph.drawOn(pdf, x, top - actual_height)
    return top - actual_height - style.spaceAfter


def _draw_attached_artwork(
    pdf: canvas.Canvas, plan: dict[str, Any], page: dict[str, Any],
    x: float, y: float, width: float, height: float,
) -> bool:
    """Embed a page image only when its resolved path stays inside the plan folder."""
    artwork = page.get("illustration_path") or page.get("artwork_path")
    if not artwork:
        return False
    base_value = plan.get("_asset_base_dir")
    if not base_value:
        raise LayoutError(f"{page.get('page_id')}: artwork path has no plan base directory")
    base = Path(base_value).resolve()
    asset = (base / artwork).resolve()
    if base not in asset.parents:
        raise LayoutError(f"{page.get('page_id')}: artwork path escapes the plan directory")
    if not asset.is_file():
        raise LayoutError(f"{page.get('page_id')}: attached artwork file is missing: {artwork}")
    pdf.drawImage(ImageReader(str(asset)), x, y, width=width, height=height,
                  preserveAspectRatio=True, anchor="c", mask="auto")
    return True



def _draw_mango(pdf: canvas.Canvas, x: float, y: float, size: float) -> None:
    """Draw a small, friendly mango pictogram using vector shapes (no image API)."""
    pdf.saveState()
    pdf.setFillColor(colors.HexColor("#F6B934"))
    path = pdf.beginPath()
    path.moveTo(x + size * 0.50, y + size * 0.08)
    path.curveTo(x + size * 0.10, y + size * 0.18, x + size * 0.13, y + size * 0.82, x + size * 0.53, y + size * 0.96)
    path.curveTo(x + size * 0.88, y + size * 0.91, x + size * 0.98, y + size * 0.35, x + size * 0.50, y + size * 0.08)
    pdf.drawPath(path, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#4C8B45"))
    pdf.ellipse(x + size * 0.52, y + size * 0.88, x + size * 0.88, y + size * 1.02, fill=1, stroke=0)
    pdf.restoreState()


def _draw_visual_model(pdf: canvas.Canvas, model: dict[str, Any], x: float, top: float,
                       max_width: float, font_name: str, symbol_colour: colors.Color) -> float:
    """Render countable learning objects directly into the PDF page."""
    if model.get("kind") != "countable_objects" or model.get("object") != "mango":
        return top
    left, right = int(model.get("left_count", 0)), int(model.get("right_count", 0))
    if left < 0 or right < 0 or left + right > 20:
        raise LayoutError("Visual mango models must contain between 0 and 20 objects")
    total = left + right
    gap = 1.5
    fixed_width = 15  # operator spacing plus the operator's reserved text width
    required_gaps = total * gap
    if total:
        available_for_objects = max_width - fixed_width - required_gaps
        if available_for_objects <= 0:
            raise LayoutError("Visual maths model is too wide for the available content area")
        size = min(8 * mm, available_for_objects / total)
        if size < 2.5 * mm:
            raise LayoutError("Visual maths objects would be too small to print clearly")
    else:
        size = 8 * mm
    baseline = top - size - 2
    current_x = x
    for _ in range(left):
        _draw_mango(pdf, current_x, baseline, size)
        current_x += size + gap
    current_x += 3
    pdf.setFillColor(symbol_colour)
    pdf.setFont(font_name, 11)
    pdf.drawString(current_x, baseline + size * 0.35, "+" if model.get("operation", "addition") == "addition" else "−")
    current_x += 12
    for _ in range(right):
        _draw_mango(pdf, current_x, baseline, size)
        current_x += size + gap
    if current_x - x > max_width + 0.01:
        raise LayoutError("Visual maths model exceeds the available content width")
    return baseline - 3



def _draw_option_card(
    pdf: canvas.Canvas,
    text: str,
    number: int,
    x: float,
    top: float,
    width: float,
    style: ParagraphStyle,
    palette: dict[str, colors.Color],
    bottom_limit: float,
) -> float:
    """Render a readable, touch-friendly choice card for young readers."""
    inner_width = width - 19 * mm
    paragraph = Paragraph(_safe(text), style)
    _, text_height = paragraph.wrap(inner_width, top - bottom_limit)
    card_height = max(15 * mm, text_height + 7 * mm)
    card_bottom = top - card_height
    if card_bottom < bottom_limit:
        raise LayoutError("Choice cards exceed the available page space; shorten the options")
    pdf.setFillColor(palette["panel"])
    pdf.roundRect(x, card_bottom, width, card_height, 3 * mm, fill=1, stroke=0)
    pdf.setFillColor(palette["accent"])
    pdf.roundRect(x, card_bottom, 2 * mm, card_height, 1 * mm, fill=1, stroke=0)
    badge_x = x + 8 * mm
    badge_y = card_bottom + card_height / 2
    pdf.setFillColor(palette["primary"])
    pdf.circle(badge_x, badge_y, 4 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont(style.fontName, 8)
    pdf.drawCentredString(badge_x, badge_y - 2.7, str(number))
    paragraph.drawOn(pdf, x + 15 * mm, card_bottom + (card_height - text_height) / 2)
    return card_bottom - 3 * mm

def _draw_page(pdf: canvas.Canvas, plan: dict[str, Any], page: dict[str, Any],
               page_number: int, page_count: int, page_size: tuple[float, float],
               edition: str = "original") -> None:
    width, height = page_size
    margin = min(18 * mm, width * 0.11)
    content_width = width - 2 * margin
    top = height - margin
    bottom = margin + 12 * mm
    design = resolve_design(plan)
    palette = {key: colors.HexColor(value) for key, value in design["palette"].items()}
    # Give successive pages a gentle rotation of cheerful colour surfaces. The
    # page itself remains white, while activities and illustration frames feel
    # lively without turning the whole book into a wall of colour.
    page_surfaces = [palette["panel"], *[
        colors.HexColor(value) for value in design["play_surfaces"]
    ]]
    palette["panel"] = page_surfaces[(page_number - 1) % len(page_surfaces)]
    scale = design["type"]
    title_style = ParagraphStyle(
        "pageTitle", fontName=design["fonts"]["bold"], fontSize=scale["title"], leading=scale["title"] + 4,
        textColor=palette["primary"], spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "section", fontName=design["fonts"]["bold"], fontSize=scale["section"], leading=scale["section"] + 4,
        textColor=palette["primary"], spaceBefore=6, spaceAfter=6,
        backColor=palette["panel"], borderPadding=(3, 6, 3, 6), borderRadius=5,
    )
    body_style = ParagraphStyle(
        "body", fontName=design["fonts"]["regular"], fontSize=scale["body"], leading=scale["leading"],
        textColor=palette["ink"], spaceAfter=7,
    )
    small_style = ParagraphStyle(
        "small", fontName=design["fonts"]["regular"], fontSize=scale["caption"], leading=max(11, scale["leading"] - 2),
        textColor=palette["muted"], spaceAfter=5,
    )

    # Keep the physical page background pure white for clean, economical printing.
    pdf.setFillColor(colors.white)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    cursor = top
    artwork_drawn = False
    illustrated_families = {"picture_book", "storybook", "fairy_tale_folktale", "beginner_reader"}
    if edition == "answer_key" or page_number == 1 or plan.get("category") not in illustrated_families:
        cursor = _paragraph(pdf, plan["title"], margin, cursor, content_width,
                            title_style, cursor - bottom)
    if edition == "answer_key":
        cursor = _paragraph(pdf, "Answer key", margin, cursor, content_width,
                            section_style, cursor - bottom)

    # Activity and life-skills templates place their instruction beside the
    # scenario/options below. Do not render the shared instruction a second time.
    instruction = page.get("instruction")
    if instruction and plan.get("category") not in {"activity", "life_skills"}:
        cursor = _paragraph(pdf, instruction, margin, cursor, content_width,
                            body_style, cursor - bottom)

    if edition != "answer_key" and page.get("support_materials"):
        cursor = _paragraph(pdf, "You will need:", margin, cursor, content_width, section_style, cursor - bottom)
        materials = page["support_materials"]
        labels = [str(item.get("name", "")).strip() if isinstance(item, dict) else str(item).strip() for item in materials]
        cursor = _paragraph(pdf, " • ".join(label for label in labels if label), margin, cursor, content_width, body_style, cursor - bottom)
    if edition == "answer_key":
        answers = page.get("answers", [])
        for index, answer in enumerate(answers, start=1):
            label = answer.get("puzzle_id") or answer.get("question_id") or f"Answer {index}"
            value = answer.get("answer", answer.get("answers", ""))
            if isinstance(value, list):
                value = "; ".join(str(item) for item in value)
            explanation = answer.get("explanation")
            line = f"{label}. {value}"
            if explanation:
                line += f"\n{explanation}"
            cursor = _paragraph(pdf, line, margin, cursor, content_width,
                                body_style, cursor - bottom)
    elif plan.get("category") == "storybook" or plan.get("category") == "picture_book" or plan.get("category") == "fairy_tale_folktale":
        story = page.get("text") or page.get("page_text") or page.get("content")
        if story:
            cursor = _paragraph(pdf, story, margin, cursor, content_width,
                                body_style, cursor - bottom)
        scene = page.get("scene_description")
        if scene or page.get("illustration_path"):
            box_height = min(138 * mm, cursor - bottom - 8 * mm)
            if box_height < 28 * mm:
                raise LayoutError(f"{page.get('page_id')}: not enough room for the illustration")
            artwork = bool(page.get("illustration_path") or page.get("artwork_path"))
            image_width = min(content_width - 6 * mm, (box_height - 6 * mm) * (874 / 1240)) if artwork else content_width
            image_x = margin + (content_width - image_width) / 2
            pdf.setFillColor(palette["panel"])
            pdf.roundRect(image_x, cursor - box_height, image_width, box_height, 5, fill=1, stroke=0)
            artwork_drawn = _draw_attached_artwork(
                pdf, plan, page, image_x + 3 * mm, cursor - box_height + 3 * mm,
                image_width - 6 * mm, box_height - 6 * mm,
            )
            if not artwork_drawn:
                placeholder_cursor = _paragraph(pdf, "ILLUSTRATION PLACEHOLDER (NOT FINAL)",
                                                 margin + 8 * mm, cursor - 7 * mm, content_width - 16 * mm,
                                                 section_style, box_height - 10 * mm)
                _paragraph(pdf, scene or "Final illustration required.",
                           margin + 8 * mm, placeholder_cursor - 2 * mm,
                           content_width - 16 * mm, small_style, box_height - 18 * mm)
            cursor -= box_height + 5 * mm
    elif plan.get("category") in {"beginner_reader", "chapter_book"}:
        heading = page.get("heading")
        if heading:
            cursor = _paragraph(pdf, heading, margin, cursor, content_width,
                                section_style, cursor - bottom)
        story = page.get("story_text") or page.get("text") or page.get("content")
        if story:
            cursor = _paragraph(pdf, story, margin, cursor, content_width,
                                body_style, cursor - bottom)
        scene = page.get("illustration_brief")
        if scene or page.get("illustration_path"):
            box_height = min(128 * mm, cursor - bottom - 8 * mm)
            if box_height < 28 * mm:
                raise LayoutError(
                    f"{page.get('page_id')}: not enough room for the illustration; "
                    "shorten or reflow the story text"
                )
            artwork = bool(page.get("illustration_path") or page.get("artwork_path"))
            image_width = min(content_width - 6 * mm, (box_height - 6 * mm) * (874 / 1240)) if artwork else content_width
            image_x = margin + (content_width - image_width) / 2
            pdf.setFillColor(palette["panel"])
            pdf.roundRect(image_x, cursor - box_height, image_width, box_height, 5, fill=1, stroke=0)
            artwork_drawn = _draw_attached_artwork(
                pdf, plan, page, image_x + 3 * mm, cursor - box_height + 3 * mm,
                image_width - 6 * mm, box_height - 6 * mm,
            )
            if not artwork_drawn:
                placeholder_cursor = _paragraph(pdf, "ILLUSTRATION BRIEF — ARTWORK NOT INCLUDED",
                                                 margin + 6 * mm, cursor - 6 * mm, content_width - 12 * mm,
                                                 small_style, box_height - 8 * mm)
                _paragraph(pdf, scene or "Final illustration required.",
                           margin + 6 * mm, placeholder_cursor - 2 * mm,
                           content_width - 12 * mm, small_style, box_height - 12 * mm)
            cursor -= box_height + 4 * mm
    elif plan.get("category") == "poetry_rhymes":
        if page.get("heading"):
            cursor = _paragraph(pdf, page["heading"], margin, cursor, content_width,
                                section_style, cursor - bottom)
        if page.get("poem"):
            cursor = _paragraph(pdf, page["poem"], margin, cursor, content_width,
                                body_style, cursor - bottom)
        if page.get("reading_prompt"):
            cursor = _paragraph(pdf, page["reading_prompt"], margin, cursor,
                                content_width, small_style, cursor - bottom)
    elif plan.get("category") in {"life_skills", "activity"}:
        if page.get("heading"):
            cursor = _paragraph(pdf, page["heading"], margin, cursor, content_width,
                                section_style, cursor - bottom)
        if page.get("scenario"):
            cursor = _paragraph(pdf, page["scenario"], margin, cursor,
                                content_width, body_style, cursor - bottom)
        if page.get("instruction"):
            cursor = _paragraph(pdf, page["instruction"], margin, cursor,
                                content_width, body_style, cursor - bottom)
        for option_index, option in enumerate(page.get("options", []), start=1):
            cursor = _draw_option_card(
                pdf, str(option), option_index, margin, cursor, content_width,
                body_style, palette, bottom,
            )
        if page.get("child_action"):
            cursor = _paragraph(pdf, "Circle, match or select the answer. No drawing is required.",
                                margin, cursor, content_width, small_style, cursor - bottom)
    elif plan.get("category") == "educational" and page.get("questions"):
        if page.get("heading"):
            cursor = _paragraph(pdf, page["heading"], margin, cursor,
                                content_width, section_style, cursor - bottom)
        if page.get("passage"):
            cursor = _paragraph(pdf, page["passage"], margin, cursor,
                                content_width, body_style, cursor - bottom)
        if page.get("section"):
            cursor = _paragraph(pdf, page["section"], margin, cursor,
                                content_width, small_style, cursor - bottom)
        for index, question in enumerate(page["questions"], start=1):
            cursor = _paragraph(pdf, f"{index}. {question.get('prompt', '')}    __________________",
                                margin, cursor, content_width, body_style, cursor - bottom)
            visual = question.get("visual_model")
            if visual:
                if visual.get("kind") == "countable_objects":
                    visual = {**visual, "operation": "addition" if "+" in question.get("prompt", "") else "subtraction"}
                cursor = _draw_visual_model(
                    pdf, visual, margin + 5 * mm, cursor, content_width - 10 * mm,
                    design["fonts"]["bold"], palette["primary"],
                )
    elif plan.get("category") == "puzzle" and page.get("puzzles"):
        for index, puzzle in enumerate(page["puzzles"], start=1):
            instruction_text = puzzle.get("instruction")
            prompt = puzzle.get("prompt")
            options = puzzle.get("options") or puzzle.get("items")
            content = f"{index}. "
            if instruction_text:
                content += f"{instruction_text}\n"
            if prompt:
                content += f"{prompt}\n"
            if options:
                content += "   ".join(str(option) for option in options)
            cursor = _paragraph(pdf, content, margin, cursor, content_width,
                                body_style, cursor - bottom)
    elif plan.get("category") == "early_learning":
        cursor = _paragraph(pdf, page.get("heading", "Let's learn!"), margin, cursor,
                            content_width, section_style, cursor - bottom)
        if page.get("instruction"):
            cursor = _paragraph(pdf, page["instruction"], margin, cursor,
                                content_width, body_style, cursor - bottom)
        options = page.get("options", [])
        for option_index, option in enumerate(options, start=1):
            cursor = _draw_option_card(
                pdf, str(option), option_index, margin, cursor, content_width,
                body_style, palette, bottom,
            )
        if page.get("child_action"):
            cursor = _paragraph(pdf, "Choose one answer.", margin, cursor,
                                content_width, small_style, cursor - bottom)
    elif plan.get("category") == "knowledge_reference":
        cursor = _paragraph(pdf, page.get("heading", "Explore"), margin, cursor,
                            content_width, section_style, cursor - bottom)
        for key, label in (("fact", "Did you know?"), ("why_it_matters", "Remember"), ("explore", "Explore safely")):
            if page.get(key):
                cursor = _paragraph(pdf, label, margin, cursor, content_width,
                                    section_style, cursor - bottom)
                cursor = _paragraph(pdf, page[key], margin, cursor, content_width,
                                    body_style, cursor - bottom)
    elif plan.get("category") == "stem_exploration":
        cursor = _paragraph(pdf, page.get("heading", "Explore"), margin, cursor,
                            content_width, section_style, cursor - bottom)
        for key, label in (("materials", "Materials"), ("equipment", "Equipment"), ("method", "What to do"), ("safety", "Safety first"), ("reflect", "Think about it")):
            if page.get(key):
                cursor = _paragraph(pdf, label, margin, cursor, content_width,
                                    section_style, cursor - bottom)
                cursor = _paragraph(pdf, page[key], margin, cursor, content_width,
                                    body_style, cursor - bottom)
    elif plan.get("category") == "comic":
        cursor = _paragraph(pdf, page.get("heading", "Comic scene"), margin, cursor,
                            content_width, section_style, cursor - bottom)
        panels = page.get("panels", [])
        panel_artwork = [
            bool(panel.get("illustration_path") or panel.get("artwork_path"))
            for panel in panels
        ]
        if any(panel_artwork) and not all(panel_artwork):
            raise LayoutError(
                f"{page.get('page_id')}: comic artwork must be supplied for every panel or none"
            )
        if panels and all(panel_artwork):
            gap = 2.5 * mm
            available_height = cursor - bottom - 1 * mm
            panel_height = (available_height - gap * (len(panels) - 1)) / len(panels)
            if panel_height < 34 * mm:
                raise LayoutError(f"{page.get('page_id')}: not enough room for illustrated comic panels")
            for panel_index, panel in enumerate(panels):
                panel_bottom = cursor - panel_height
                pdf.setFillColor(palette["panel"])
                pdf.roundRect(margin, panel_bottom, content_width, panel_height, 3 * mm, fill=1, stroke=0)
                art_height = panel_height * 0.48
                art_y = panel_bottom + panel_height - art_height - 2 * mm
                _draw_attached_artwork(
                    pdf, plan, panel, margin + 3 * mm, art_y,
                    content_width - 6 * mm, art_height,
                )
                dialogue = panel.get("dialogue")
                if dialogue:
                    line = f"{panel.get('character', 'Character')}: {dialogue}"
                    dialogue_style = ParagraphStyle(
                        "comicDialogue", parent=small_style, fontName=design["fonts"]["bold"],
                        textColor=palette["ink"], spaceAfter=0,
                    )
                    _paragraph(
                        pdf, line, margin + 4 * mm, panel_bottom + panel_height - art_height - 3 * mm,
                        content_width - 8 * mm, dialogue_style,
                        max(1, art_y - panel_bottom - 1 * mm),
                    )
                cursor = panel_bottom - (gap if panel_index < len(panels) - 1 else 0)
        elif page.get("illustration_path") or page.get("artwork_path"):
            # One original page illustration carries the visual sequence; keep
            # dialogue as selectable text rather than leaving panel placeholders.
            image_height = min(112 * mm, cursor - bottom - 8 * mm)
            if image_height < 35 * mm:
                raise LayoutError(f"{page.get('page_id')}: comic artwork area is too small")
            artwork_drawn = _draw_attached_artwork(
                pdf, plan, page, margin + 2 * mm, cursor - image_height,
                content_width - 4 * mm, image_height - 2 * mm,
            )
            cursor -= image_height + 3 * mm
            for panel in panels:
                dialogue = panel.get("dialogue")
                if dialogue:
                    line = f"{panel.get('character', 'Character')}: {dialogue}"
                    cursor = _paragraph(pdf, line, margin + 2 * mm, cursor,
                                        content_width - 4 * mm, small_style, cursor - bottom)
        elif panels:
            gap = 3 * mm
            available_height = cursor - bottom
            # Keep physical clearance above the footer; exact-fit arithmetic can
            # otherwise round a panel edge fractionally into the footer area.
            usable_height = available_height - 1 * mm
            panel_height = min(
                58 * mm,
                max(24 * mm, (usable_height - gap * (len(panels) - 1)) / len(panels)),
            )
            required_height = len(panels) * panel_height + (len(panels) - 1) * gap
            if required_height > usable_height + 0.01:
                raise LayoutError(f"{page.get('page_id')}: comic panels do not fit")
            for panel_index, panel in enumerate(panels):
                panel_bottom = cursor - panel_height
                pdf.setFillColor(palette["panel"])
                pdf.roundRect(margin, panel_bottom, content_width, panel_height, 4, fill=1, stroke=0)
                inner = cursor - 5 * mm
                inner = _paragraph(pdf, f"PANEL {panel.get('panel_number', '')} — ART PLACEHOLDER",
                                   margin + 5 * mm, inner, content_width - 10 * mm,
                                   small_style, panel_height - 8 * mm)
                inner = _paragraph(pdf, panel.get("visual", ""), margin + 5 * mm, inner,
                                   content_width - 10 * mm, small_style, inner - panel_bottom - 2 * mm)
                if panel.get("dialogue"):
                    _paragraph(pdf, f"{panel.get('character', 'Character')}: {panel['dialogue']}",
                               margin + 5 * mm, inner, content_width - 10 * mm,
                               body_style, inner - panel_bottom - 2 * mm)
                cursor = panel_bottom - (gap if panel_index < len(panels) - 1 else 0)
    else:
        for key in ("heading", "text", "page_text", "content", "activity"):
            value = page.get(key)
            if isinstance(value, str) and value.strip():
                cursor = _paragraph(pdf, value, margin, cursor, content_width,
                                    body_style, cursor - bottom)

    # Attached illustrations for non-story categories must be embedded in the
    # actual interior PDF too; keeping PNGs beside a PDF is not page coverage.
    if not artwork_drawn and (page.get("illustration_path") or page.get("artwork_path")):
        available = cursor - bottom - 4 * mm
        if available < 28 * mm:
            raise LayoutError(
                f"{page.get('page_id', page_number)}: not enough room to place attached artwork"
            )
        image_height = min(62 * mm, available)
        image_y = cursor - image_height
        _draw_attached_artwork(
            pdf, plan, page, margin + 3 * mm, image_y + 2 * mm,
            content_width - 6 * mm, image_height - 4 * mm,
        )
        cursor = image_y - 4 * mm

    if cursor < bottom:
        raise LayoutError(f"{page.get('page_id', page_number)}: page content overlaps the footer")
    # Consistent running footer: page number centred, publisher mark bottom-right.
    footer_rule_y = margin + 8 * mm
    footer_text_y = margin + 3 * mm
    pdf.setStrokeColor(palette["panel"])
    pdf.setLineWidth(0.6)
    pdf.line(margin, footer_rule_y, width - margin, footer_rule_y)
    pdf.setFillColor(palette["muted"])
    pdf.setFont(design["fonts"]["regular"], 8)
    pdf.drawCentredString(width / 2, footer_text_y, str(page_number))
    pdf.setFillColor(palette["primary"])
    pdf.setFont(design["fonts"]["bold"], 7)
    pdf.drawRightString(width - margin, footer_text_y, BRAND_NAME)
    pdf.showPage()


def render_book_pdfs(
    plan_path: str | Path, output_dir: str | Path, *, require_artwork: bool = False,
) -> list[Path]:
    """Render review proofs, or refuse missing/invalid illustrations in production mode."""
    plan = load_and_validate_book_plan(plan_path)
    if require_artwork:
        from brightsprout.artwork_preflight import inspect_plan_artwork

        report = inspect_plan_artwork(plan, Path(plan_path).resolve().parent)
        if not report["passed"]:
            details = "; ".join(report["blockers"][:8])
            raise LayoutError("Production PDF blocked by artwork preflight: " + details)
        if plan["category"] == "comic":
            missing = [
                f"{page.get('page_id', 'unknown')}-panel-{panel.get('panel_number', index)}"
                for page in plan["pages"]
                for index, panel in enumerate(page.get("panels", []), start=1)
                if not (panel.get("illustration_path") or panel.get("artwork_path"))
            ]
            if missing:
                raise LayoutError("Production comic PDF requires artwork for every panel: " + ", ".join(missing[:8]))
    plan["_asset_base_dir"] = str(Path(plan_path).resolve().parent)
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    page_size = _page_size(plan)
    slug = re.sub(r"[^a-z0-9]+", "-", plan["book_id"].lower()).strip("-")
    outputs: list[Path] = []

    def render_edition(pages: list[dict[str, Any]], edition: str, suffix: str) -> Path:
        if not isinstance(pages, list) or not pages:
            raise LayoutError(f"{edition} edition has no pages")
        target = destination / f"{slug}-{suffix}.pdf"
        pdf = canvas.Canvas(str(target), pagesize=page_size, pageCompression=1)
        pdf.setFont(resolve_design(plan)["fonts"]["regular"], 8)
        pdf.setTitle(plan["title"] + ( " — Answer Key" if edition == "answer_key" else ""))
        pdf.setAuthor("BrightSprout Publishing")
        for number, page in enumerate(pages, start=1):
            _draw_page(pdf, plan, page, number, len(pages), page_size, edition)
        pdf.save()
        return target

    outputs.append(render_edition(plan["pages"], "original", "interior"))
    companion = plan.get("companion_edition")
    if isinstance(companion, dict) and companion.get("pages"):
        companion_type = companion.get("type")
        answer_edition = companion_type in {"answer_key", "solutions"}
        outputs.append(render_edition(
            companion["pages"], "answer_key" if answer_edition else "original",
            "answers" if answer_edition else "companion",
        ))
    return outputs
