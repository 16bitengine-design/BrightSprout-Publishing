"""Shared visual identity tokens and designed cover-proof generation.

Cover proofs use typography, layout and restrained geometric accents. They
reserve a clearly labelled area for final commissioned/generated artwork and
are not print-ready full-wrap covers.
"""
from __future__ import annotations

import re
import tempfile
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph

from brightsprout.book_types import load_and_validate_book_plan

BRAND_NAME = "BrightSprout Publishing"


THEMES: dict[str, dict[str, str]] = {
    # Bright, friendly colours are used as accents and soft activity surfaces;
    # body copy stays dark and pages stay white for comfortable reading/printing.
    "bright_sprout": {
        "primary": "#5946B2", "secondary": "#FFC857", "accent": "#F16B5B",
        "paper": "#FFFFFF", "ink": "#26324A", "muted": "#48566F", "panel": "#FFF2CC",
        "play_blue": "#DDF3FA", "play_mint": "#DDF4E7", "play_lilac": "#EEE7FF",
    },
    "ocean": {
        "primary": "#176B87", "secondary": "#FFC857", "accent": "#F16B5B",
        "paper": "#FFFFFF", "ink": "#193443", "muted": "#405766", "panel": "#DDF3FA",
        "play_blue": "#DDF3FA", "play_mint": "#DDF4E7", "play_lilac": "#EEE7FF",
    },
    "woodland": {
        "primary": "#397B59", "secondary": "#FFC857", "accent": "#EE795E",
        "paper": "#FFFFFF", "ink": "#263B32", "muted": "#465A50", "panel": "#E4F3DF",
        "play_blue": "#DDF3FA", "play_mint": "#DDF4E7", "play_lilac": "#EEE7FF",
    },
    "cosmic": {
        "primary": "#5946B2", "secondary": "#FFC857", "accent": "#F16B8A",
        "paper": "#FFFFFF", "ink": "#292943", "muted": "#454563", "panel": "#EEE7FF",
        "play_blue": "#DDF3FA", "play_mint": "#DDF4E7", "play_lilac": "#EEE7FF",
    },
}


_FONT_NAMES = {
    "title": "BrightSproutFredoka-Bold",
    "title_regular": "BrightSproutFredoka-Regular",
    "regular": "BrightSproutNunito-Regular",
    "bold": "BrightSproutNunito-Bold",
    "italic": "BrightSproutNunito-Italic",
    "bold_italic": "BrightSproutNunito-BoldItalic",
}


def register_book_fonts() -> dict[str, str]:
    """Register bundled Fredoka and Nunito static instances for reliable PDFs.

    The source variable fonts are bundled with their OFL notices. FontTools
    creates deterministic static instances locally so ReportLab embeds the
    exact requested weights rather than relying on variable-font support.
    """
    from fontTools.ttLib import TTFont as FontToolsTTFont
    from fontTools.varLib.instancer import instantiateVariableFont

    asset_dir = Path(__file__).resolve().parent / "assets" / "fonts"
    sources = {
        "fredoka": asset_dir / "fredoka-variable.ttf",
        "nunito": asset_dir / "nunito-variable.ttf",
        "nunito_italic": asset_dir / "nunito-italic-variable.ttf",
    }
    for path in (*sources.values(), asset_dir / "FREDOKA-OFL.txt",
                 asset_dir / "NUNITO-OFL.txt"):
        if not path.is_file():
            raise RuntimeError(f"Required bundled BrightSprout font asset is missing: {path.name}")

    cache_dir = Path(tempfile.gettempdir()) / "brightsprout-generated-fonts"
    cache_dir.mkdir(parents=True, exist_ok=True)
    instances = {
        _FONT_NAMES["title_regular"]: (sources["fredoka"], 400),
        _FONT_NAMES["title"]: (sources["fredoka"], 600),
        _FONT_NAMES["regular"]: (sources["nunito"], 400),
        _FONT_NAMES["bold"]: (sources["nunito"], 700),
        _FONT_NAMES["italic"]: (sources["nunito_italic"], 400),
        _FONT_NAMES["bold_italic"]: (sources["nunito_italic"], 700),
    }
    registered = set(pdfmetrics.getRegisteredFontNames())
    for name, (source, weight) in instances.items():
        if name in registered:
            continue
        output = cache_dir / f"{name}.ttf"
        if not output.is_file() or output.stat().st_mtime < source.stat().st_mtime:
            variable_font = FontToolsTTFont(str(source))
            axes = {
                axis.axisTag: min(max(weight if axis.axisTag == "wght" else axis.defaultValue,
                                      axis.minValue), axis.maxValue)
                for axis in variable_font["fvar"].axes
            }
            static_font = instantiateVariableFont(variable_font, axes, inplace=False)
            static_font.save(str(output))
            static_font.close()
            variable_font.close()
        pdfmetrics.registerFont(TTFont(name, str(output)))

    pdfmetrics.registerFontFamily(
        _FONT_NAMES["regular"], normal=_FONT_NAMES["regular"],
        bold=_FONT_NAMES["bold"], italic=_FONT_NAMES["italic"],
        boldItalic=_FONT_NAMES["bold_italic"],
    )
    return dict(_FONT_NAMES)


def _relative_luminance(hex_colour: str) -> float:
    """Return WCAG relative luminance for a six-digit sRGB colour."""
    channels = [int(hex_colour[index:index + 2], 16) / 255 for index in (1, 3, 5)]
    linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
              for value in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(foreground: str, background: str) -> float:
    """Calculate WCAG contrast ratio between two #RRGGBB colours."""
    first, second = sorted((_relative_luminance(foreground), _relative_luminance(background)), reverse=True)
    return (first + 0.05) / (second + 0.05)


def resolve_design(plan: dict[str, Any]) -> dict[str, Any]:
    """Resolve a named visual theme and age-appropriate type scale."""
    name = plan.get("design_theme", "bright_sprout")
    if name not in THEMES:
        raise ValueError(f"Unknown design_theme {name!r}; choose one of {', '.join(THEMES)}")
    age = plan.get("age_range", {})
    minimum, maximum = age.get("min_age", 6), age.get("max_age", 8)
    midpoint = (minimum + maximum) / 2
    if midpoint <= 2:
        scale = {"title": 29, "section": 20, "body": 17, "leading": 23}
    elif midpoint <= 5:
        scale = {"title": 27, "section": 18, "body": 15, "leading": 22}
    elif midpoint <= 8:
        scale = {"title": 24, "section": 15, "body": 13, "leading": 19}
    elif midpoint <= 10:
        scale = {"title": 21, "section": 13, "body": 12, "leading": 17}
    else:
        scale = {"title": 20, "section": 12.5, "body": 11.5, "leading": 16}
    palette = THEMES[name]
    # Body and secondary copy must remain comfortably readable on the paper tone.
    for role in ("ink", "muted"):
        ratio = contrast_ratio(palette[role], palette["paper"])
        if ratio < 4.5:
            raise ValueError(f"Theme {name!r} has insufficient {role} contrast ({ratio:.2f}:1)")
    scale.update({
        "caption": max(9, scale["body"] - 2),
        "cover_subtitle": max(10, scale["body"] - 1),
        "footer": 7,
        "paragraph_gap": 7,
        "section_gap": 4,
    })
    play_surfaces = [palette[key] for key in ("play_blue", "play_mint", "play_lilac")]
    palette = {key: palette[key] for key in ("primary", "secondary", "accent", "paper", "ink", "muted", "panel")}
    return {"name": name, "palette": palette, "play_surfaces": play_surfaces, "type": scale, "fonts": register_book_fonts()}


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
    pdf.setFont(design["fonts"]["regular"], 8)
    pdf.setTitle(f"{plan['title']} — Cover Design Proof")
    pdf.setAuthor("BrightSprout Publishing")

    paper, primary = palette["paper"], palette["primary"]
    pdf.setFillColor(paper)
    pdf.rect(0, 0, width, height, fill=1, stroke=0)

    # A lively, child-centred cover frame: rounded colour band, soft corner
    # shapes and small confetti marks. Keep the paper field light and printable.
    pdf.setFillColor(colors.HexColor("#FFF2CC"))
    pdf.circle(0, height, 34 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#DDF3FA"))
    pdf.circle(width, height * 0.58, 19 * mm, fill=1, stroke=0)
    pdf.setFillColor(primary)
    pdf.roundRect(8 * mm, height - 18 * mm, width - 16 * mm, 11 * mm,
                  5.5 * mm, fill=1, stroke=0)
    pdf.setFillColor(palette["secondary"])
    pdf.circle(width - 16 * mm, height - 12.5 * mm, 3.2 * mm, fill=1, stroke=0)
    pdf.setFillColor(palette["accent"])
    pdf.circle(width - 25 * mm, height - 12.5 * mm, 2.1 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#DDF4E7"))
    pdf.circle(10 * mm, 28 * mm, 9 * mm, fill=1, stroke=0)

    margin = 13 * mm
    title = Paragraph(
        re.sub(r"\s+", " ", plan["title"]).replace("&", "&amp;"),
        ParagraphStyle("coverTitle", fontName=design["fonts"]["bold"],
                       fontSize=design["type"]["title"] + 4,
                       leading=design["type"]["title"] + 7,
                       textColor=primary, alignment=TA_LEFT, spaceAfter=4),
    )
    title_max_height = 36 * mm
    _, title_h = title.wrap(width - 2 * margin, title_max_height)
    if title_h > title_max_height:
        raise ValueError("Cover title is too long for the selected trim; shorten it before rendering")
    title_top = height - 25 * mm
    title_panel_y = title_top - title_h - 4 * mm
    title_panel_h = title_h + 9 * mm
    pdf.setFillColor(colors.HexColor("#EEE7FF"))
    pdf.roundRect(margin - 3 * mm, title_panel_y, width - 2 * margin + 6 * mm,
                  title_panel_h, 5 * mm, fill=1, stroke=0)
    pdf.setFillColor(palette["accent"])
    pdf.circle(width - margin - 1 * mm, title_panel_y + title_panel_h - 2 * mm,
               2.2 * mm, fill=1, stroke=0)
    title.drawOn(pdf, margin, title_top - title_h)

    subtitle = plan.get("subtitle") or plan.get("tagline") or "A BrightSprout book for curious young minds"
    sub = Paragraph(str(subtitle).replace("&", "&amp;"),
                    ParagraphStyle("coverSub", fontName=design["fonts"]["regular"],
                                   fontSize=10, leading=14,
                                   textColor=palette["muted"]))
    subtitle_max_height = 18 * mm
    _, sub_h = sub.wrap(width - 2 * margin, subtitle_max_height)
    if sub_h > subtitle_max_height:
        raise ValueError("Cover subtitle is too long for the selected trim; shorten it before rendering")
    subtitle_top = title_top - title_h - 4 * mm
    sub.drawOn(pdf, margin, subtitle_top - sub_h)

    art_top = subtitle_top - sub_h - 7 * mm
    art_bottom = 38 * mm
    art_height = art_top - art_bottom
    if art_height < 35 * mm:
        raise ValueError("Cover title/subtitle leave too little room for artwork; shorten the cover copy")
    art_x, art_y = margin + 3 * mm, art_top - art_height + 3 * mm
    art_w, art_h = width - 2 * margin - 6 * mm, art_height - 6 * mm
    pdf.setFillColor(palette["panel"])
    pdf.roundRect(margin, art_top - art_height, width - 2 * margin, art_height,
                  5 * mm, fill=1, stroke=0)
    cover_art = plan.get("cover_artwork_path")
    if cover_art:
        base = Path(plan_path).resolve().parent
        artwork_path = (base / str(cover_art)).resolve()
        if base not in artwork_path.parents or not artwork_path.is_file():
            raise ValueError("cover_artwork_path must point to an existing file inside the plan directory")
        pdf.drawImage(ImageReader(str(artwork_path)), art_x, art_y,
                      width=art_w, height=art_h, preserveAspectRatio=True,
                      anchor="c", mask="auto")
    else:
        pdf.setStrokeColor(palette["muted"])
        pdf.setDash(3, 3)
        pdf.roundRect(margin + 4 * mm, art_top - art_height + 4 * mm,
                      width - 2 * margin - 8 * mm, art_height - 8 * mm,
                      3 * mm, fill=0, stroke=1)
        pdf.setDash()
        pdf.setFillColor(palette["muted"])
        pdf.setFont(design["fonts"]["bold"], 9)
        pdf.drawCentredString(width / 2, art_top - art_height / 2 + 4 * mm,
                              "FINAL COVER ILLUSTRATION AREA")
        pdf.setFont(design["fonts"]["regular"], 7.5)
        pdf.drawCentredString(width / 2, art_top - art_height / 2 - 3 * mm,
                              "Artwork not yet supplied — design proof only")

    footer_y = 21 * mm
    pdf.setFillColor(primary)
    pdf.roundRect(margin, footer_y, width - 2 * margin, 10 * mm, 3 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont(design["fonts"]["bold"], 8)
    pdf.drawCentredString(width / 2, footer_y + 3.5 * mm, BRAND_NAME.upper())

    age = plan["age_range"]
    pdf.setFillColor(palette["ink"])
    pdf.setFont(design["fonts"]["bold"], 8)
    pdf.drawString(margin, 10 * mm, f"AGES {age['min_age']}-{age['max_age']}")
    pdf.setFont(design["fonts"]["regular"], 7)
    pdf.drawCentredString(width / 2, 10 * mm, plan["category"].replace("_", " ").upper())
    pdf.setFillColor(primary)
    pdf.setFont(design["fonts"]["bold"], 6.5)
    pdf.drawRightString(width - margin, 10 * mm, BRAND_NAME)
    pdf.showPage()
    pdf.save()
    return target
