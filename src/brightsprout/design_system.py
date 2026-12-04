"""Shared visual identity tokens and designed cover-proof generation.

Cover proofs use typography, layout and restrained geometric accents. They
reserve a clearly labelled area for final commissioned/generated artwork and
are not print-ready full-wrap covers.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

from brightsprout.book_types import load_and_validate_book_plan

THEMES: dict[str, dict[str, str]] = {
    "bright_sprout": {
        "primary": "#174C3C", "secondary": "#F2A93B", "accent": "#E56B55",
        "paper": "#FFF9ED", "ink": "#20332D", "muted": "#5C7068", "panel": "#E7F0E8",
    },
    "ocean": {
        "primary": "#164E63", "secondary": "#F2B84B", "accent": "#E87962",
        "paper": "#F1FAFC", "ink": "#19343D", "muted": "#58717A", "panel": "#DCEEF2",
    },
    "woodland": {
        "primary": "#465B35", "secondary": "#D7A64A", "accent": "#B96E4B",
        "paper": "#FBF6E9", "ink": "#343B2B", "muted": "#73765F", "panel": "#E9E8D5",
    },
    "cosmic": {
        "primary": "#393B73", "secondary": "#F0C75E", "accent": "#E58C9B",
        "paper": "#F6F3FF", "ink": "#292943", "muted": "#666582", "panel": "#E8E4F5",
    },
}


def resolve_design(plan: dict[str, Any]) -> dict[str, Any]:
    """Resolve a named visual theme and age-appropriate type scale."""
    name = plan.get("design_theme", "bright_sprout")
    if name not in THEMES:
        raise ValueError(f"Unknown design_theme {name!r}; choose one of {', '.join(THEMES)}")
    age = plan.get("age_range", {})
    minimum, maximum = age.get("min_age", 6), age.get("max_age", 8)
    midpoint = (minimum + maximum) / 2
    if midpoint <= 2:
        scale = {"title": 27, "section": 19, "body": 17, "leading": 23}
    elif midpoint <= 5:
        scale = {"title": 23, "section": 15, "body": 13, "leading": 18}
    elif midpoint <= 8:
        scale = {"title": 20, "section": 12, "body": 10.5, "leading": 15}
    elif midpoint <= 10:
        scale = {"title": 18, "section": 11, "body": 10, "leading": 14}
    else:
        scale = {"title": 17, "section": 10.5, "body": 9.5, "leading": 13}
    return {"name": name, "palette": THEMES[name], "type": scale}


def render_cover_pdf(plan_path: str | Path, output_path: str | Path) -> Path:
    """Create a front-cover design proof with an artwork reservation zone."""
    plan = load_and_validate_book_plan(plan_path)
    design = resolve_design(plan)
    palette = {key: colors.HexColor(value) for key, value in design["palette"].items()}
    trim = plan.get("trim_size", "A5")
    if trim == "CUSTOM":
        size = plan["custom_trim_mm"]
        width, height = float(size["width"]) * mm, float(size["height"]) * mm
    else:
        from brightsprout.layout_renderer import PAGE_SIZES
        width, height = PAGE_SIZES[trim]
    if width < 100 * mm or height < 130 * mm:
        raise ValueError("Cover design requires a trim of at least 100 × 130 mm")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(target), pagesize=(width, height), pageCompression=1)
    pdf.setTitle(f"{plan['title']} — Cover Design Proof")
    pdf.setAuthor("BrightSprout Publishing")

    paper, primary = palette["paper"], palette["primary"]
    pdf.setFillColor(paper)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColor(primary)
    pdf.rect(0, height - 13 * mm, width, 13 * mm, fill=1, stroke=0)
    pdf.setFillColor(palette["secondary"])
    pdf.circle(width - 13 * mm, height - 13 * mm, 5 * mm, fill=1, stroke=0)
    pdf.setFillColor(palette["accent"])
    pdf.circle(width - 24 * mm, height - 13 * mm, 2.8 * mm, fill=1, stroke=0)

    margin = 13 * mm
    title = Paragraph(
        re.sub(r"\s+", " ", plan["title"]).replace("&", "&amp;"),
        ParagraphStyle("coverTitle", fontName="Helvetica-Bold",
                       fontSize=design["type"]["title"] + 4,
                       leading=design["type"]["title"] + 7,
                       textColor=primary, alignment=TA_LEFT, spaceAfter=4),
    )
    _, title_h = title.wrap(width - 2 * margin, height * 0.24)
    title.drawOn(pdf, margin, height - 25 * mm - title_h)

    subtitle = plan.get("subtitle") or plan.get("tagline") or "A BrightSprout book for curious young minds"
    sub = Paragraph(str(subtitle).replace("&", "&amp;"),
                    ParagraphStyle("coverSub", fontName="Helvetica",
                                   fontSize=10, leading=14,
                                   textColor=palette["muted"]))
    _, sub_h = sub.wrap(width - 2 * margin, 22 * mm)
    sub.drawOn(pdf, margin, height - 30 * mm - title_h - sub_h)

    art_top = height - 68 * mm - title_h - sub_h
    art_bottom = 38 * mm
    art_height = max(35 * mm, art_top - art_bottom)
    pdf.setFillColor(palette["panel"])
    pdf.roundRect(margin, art_top - art_height, width - 2 * margin, art_height,
                  5 * mm, fill=1, stroke=0)
    pdf.setStrokeColor(palette["muted"])
    pdf.setDash(3, 3)
    pdf.roundRect(margin + 4 * mm, art_top - art_height + 4 * mm,
                  width - 2 * margin - 8 * mm, art_height - 8 * mm,
                  3 * mm, fill=0, stroke=1)
    pdf.setDash()
    pdf.setFillColor(palette["muted"])
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawCentredString(width / 2, art_top - art_height / 2 + 4 * mm,
                          "FINAL COVER ILLUSTRATION AREA")
    pdf.setFont("Helvetica", 7.5)
    pdf.drawCentredString(width / 2, art_top - art_height / 2 - 3 * mm,
                          "Artwork not yet supplied — design proof only")

    footer_y = 21 * mm
    pdf.setFillColor(primary)
    pdf.roundRect(margin, footer_y, width - 2 * margin, 10 * mm, 3 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawCentredString(width / 2, footer_y + 3.5 * mm, "BRIGHTSPROUT PUBLISHING")

    age = plan["age_range"]
    pdf.setFillColor(palette["ink"])
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin, 10 * mm, f"AGES {age['min_age']}-{age['max_age']}")
    pdf.setFont("Helvetica", 7)
    pdf.drawRightString(width - margin, 10 * mm, plan["category"].replace("_", " ").upper())
    pdf.showPage()
    pdf.save()
    return target
