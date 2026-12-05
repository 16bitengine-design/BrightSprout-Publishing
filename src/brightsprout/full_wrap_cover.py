"""Printer-profile-aware full-wrap cover layout proofs.

The renderer places front, spine and back panels using explicit printer
measurements. Output remains a proof: final artwork, colour management,
PDF/X compliance and printer approval are outside this module.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph

from brightsprout.book_types import load_and_validate_book_plan
from brightsprout.design_system import BRAND_NAME, resolve_design

TRIM_MM = {
    "A4": (210.0, 297.0),
    "A5": (148.0, 210.0),
    "A6": (105.0, 148.0),
    "US_LETTER": (215.9, 279.4),
}


class CoverSpecError(ValueError):
    """Raised when a printer cover specification is incomplete or incompatible."""


def _trim_dimensions(plan: dict[str, Any]) -> tuple[float, float]:
    trim = plan.get("trim_size", "A5")
    if trim == "CUSTOM":
        dimensions = plan.get("custom_trim_mm", {})
        try:
            return float(dimensions["width"]), float(dimensions["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise CoverSpecError("CUSTOM trim requires numeric width and height") from exc
    try:
        return TRIM_MM[trim]
    except KeyError as exc:
        raise CoverSpecError(f"Unsupported trim size: {trim}") from exc


def validate_printer_cover_spec(plan: dict[str, Any], spec: dict[str, Any]) -> dict[str, float]:
    """Validate explicit printer trim, bleed, spine and safe-area measurements."""
    trim_width, trim_height = _trim_dimensions(plan)
    try:
        supplied_width = float(spec["trim_width_mm"])
        supplied_height = float(spec["trim_height_mm"])
        bleed = float(spec["bleed_mm"])
        spine = float(spec["spine_width_mm"])
        safe = float(spec["safe_margin_mm"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CoverSpecError(
            "Printer spec requires trim_width_mm, trim_height_mm, bleed_mm, spine_width_mm and safe_margin_mm"
        ) from exc
    if abs(supplied_width - trim_width) > 0.1 or abs(supplied_height - trim_height) > 0.1:
        raise CoverSpecError(
            f"Printer trim {supplied_width:g} × {supplied_height:g} mm does not match book trim "
            f"{trim_width:g} × {trim_height:g} mm"
        )
    if not (0 <= bleed <= 10):
        raise CoverSpecError("bleed_mm must be between 0 and 10")
    if not (0 <= spine <= 30):
        raise CoverSpecError("spine_width_mm must be between 0 and 30")
    if not (2 <= safe <= min(trim_width, trim_height) / 4):
        raise CoverSpecError("safe_margin_mm is outside supported bounds")
    if not isinstance(spec.get("printer_name"), str) or not spec["printer_name"].strip():
        raise CoverSpecError("printer_name is required so the profile can be traced")
    if not isinstance(spec.get("binding"), str) or not spec["binding"].strip():
        raise CoverSpecError("binding is required")
    return {
        "trim_width_mm": trim_width,
        "trim_height_mm": trim_height,
        "bleed_mm": bleed,
        "spine_width_mm": spine,
        "safe_margin_mm": safe,
        "wrap_width_mm": 2 * trim_width + spine + 2 * bleed,
        "wrap_height_mm": trim_height + 2 * bleed,
    }


def render_full_wrap_cover(
    plan_path: str | Path,
    printer_spec_path: str | Path,
    output_path: str | Path,
) -> Path:
    """Render a back/spine/front cover layout proof from explicit printer specs."""
    plan = load_and_validate_book_plan(plan_path)
    try:
        spec = json.loads(Path(printer_spec_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CoverSpecError(f"Could not read printer specification: {exc}") from exc
    if not isinstance(spec, dict):
        raise CoverSpecError("Printer specification root must be a JSON object")
    dimensions = validate_printer_cover_spec(plan, spec)
    cover_value = plan.get("cover_artwork_path")
    if not isinstance(cover_value, str) or not cover_value.strip():
        raise CoverSpecError("A real cover_artwork_path is required; placeholder covers cannot be rendered")
    cover_relative = Path(cover_value)
    if cover_relative.is_absolute() or ".." in cover_relative.parts:
        raise CoverSpecError("Cover artwork path must remain inside the plan directory")
    plan_root = Path(plan_path).resolve().parent
    cover_path = (plan_root / cover_relative).resolve()
    if plan_root not in cover_path.parents or not cover_path.is_file():
        raise CoverSpecError(f"Cover artwork file is missing or unsafe: {cover_value}")
    try:
        with ImageReader(str(cover_path)) as cover_image:
            cover_image.getSize()
    except Exception as exc:
        raise CoverSpecError(f"Cover artwork is not a readable image: {exc}") from exc
    back_cover_copy = spec.get("back_cover_copy")
    if not isinstance(back_cover_copy, str) or not back_cover_copy.strip():
        raise CoverSpecError("Final back_cover_copy is required; placeholder copy is not permitted")
    design = resolve_design(plan)
    palette = {key: colors.HexColor(value) for key, value in design["palette"].items()}

    bleed = dimensions["bleed_mm"] * mm
    trim_w = dimensions["trim_width_mm"] * mm
    trim_h = dimensions["trim_height_mm"] * mm
    spine_w = dimensions["spine_width_mm"] * mm
    safe = dimensions["safe_margin_mm"] * mm
    page_w = dimensions["wrap_width_mm"] * mm
    page_h = dimensions["wrap_height_mm"] * mm
    back_x = bleed
    spine_x = bleed + trim_w
    front_x = spine_x + spine_w
    trim_y = bleed

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(target), pagesize=(page_w, page_h), pageCompression=1)
    pdf.setFont(design["fonts"]["regular"], 8)
    pdf.setTitle(f"{plan['title']} — Full Wrap Cover Layout Proof")
    pdf.setAuthor("BrightSprout Publishing")
    pdf.setSubject(f"Printer profile: {spec['printer_name']}")

    pdf.setFillColor(palette["paper"])
    pdf.rect(0, 0, page_w, page_h, fill=1, stroke=0)
    pdf.setFillColor(palette["panel"])
    pdf.rect(back_x, trim_y, trim_w, trim_h, fill=1, stroke=0)
    pdf.setFillColor(palette["paper"])
    pdf.rect(front_x, trim_y, trim_w, trim_h, fill=1, stroke=0)
    if spine_w > 0:
        pdf.setFillColor(palette["primary"])
        pdf.rect(spine_x, trim_y, spine_w, trim_h, fill=1, stroke=0)

    # Panel-safe guides and trim lines are included for the printer's review.
    pdf.saveState()
    pdf.setStrokeColor(palette["muted"])
    pdf.setDash(2, 2)
    pdf.rect(back_x + safe, trim_y + safe, trim_w - 2 * safe, trim_h - 2 * safe, fill=0, stroke=1)
    pdf.rect(front_x + safe, trim_y + safe, trim_w - 2 * safe, trim_h - 2 * safe, fill=0, stroke=1)
    if spine_w > 0:
        pdf.line(spine_x, trim_y, spine_x, trim_y + trim_h)
        pdf.line(front_x, trim_y, front_x, trim_y + trim_h)
    pdf.setDash()
    pdf.setStrokeColor(colors.HexColor("#C43D3D"))
    pdf.rect(back_x, trim_y, trim_w, trim_h, fill=0, stroke=1)
    pdf.rect(front_x, trim_y, trim_w, trim_h, fill=0, stroke=1)
    pdf.restoreState()

    margin = safe + back_x
    back_copy = back_cover_copy.strip()
    back_style = ParagraphStyle(
        "backCopy", fontName=design["fonts"]["regular"], fontSize=9, leading=13,
        textColor=palette["ink"], alignment=TA_LEFT,
    )
    back = Paragraph(escape(str(back_copy)), back_style)
    _, back_height = back.wrap(trim_w - 2 * safe, trim_h * 0.55)
    back.drawOn(pdf, margin, trim_y + trim_h - safe - back_height)

    # Barcode reserve remains empty and clearly identified.
    barcode_w, barcode_h = 34 * mm, 22 * mm
    barcode_x = back_x + trim_w - safe - barcode_w
    barcode_y = trim_y + safe
    pdf.setStrokeColor(palette["muted"])
    pdf.rect(barcode_x, barcode_y, barcode_w, barcode_h, fill=0, stroke=1)
    pdf.setFont(design["fonts"]["regular"], 6)
    pdf.setFillColor(palette["muted"])
    pdf.drawCentredString(barcode_x + barcode_w / 2, barcode_y + barcode_h / 2, "BARCODE RESERVE")

    # Front panel title, age/category labels and supplied final artwork.
    front_margin = front_x + safe
    title = Paragraph(
        escape(str(plan["title"])),
        ParagraphStyle("wrapTitle", fontName=design["fonts"]["bold"],
                       fontSize=design["type"]["title"] + 4,
                       leading=design["type"]["title"] + 7,
                       textColor=palette["primary"]),
    )
    _, title_h = title.wrap(trim_w - 2 * safe, trim_h * 0.22)
    title.drawOn(pdf, front_margin, trim_y + trim_h - safe - title_h)
    subtitle_text = plan.get("subtitle") or plan.get("tagline") or "A BrightSprout book for curious young minds"
    subtitle = Paragraph(escape(str(subtitle_text)),
                         ParagraphStyle("wrapSubtitle", fontName=design["fonts"]["regular"], fontSize=9,
                                        leading=12, textColor=palette["muted"]))
    _, subtitle_h = subtitle.wrap(trim_w - 2 * safe, 18 * mm)
    subtitle.drawOn(pdf, front_margin, trim_y + trim_h - safe - title_h - subtitle_h - 4 * mm)

    art_top = trim_y + trim_h - safe - title_h - subtitle_h - 18 * mm
    art_bottom = trim_y + safe + 18 * mm
    art_h = max(30 * mm, art_top - art_bottom)
    pdf.drawImage(
        ImageReader(str(cover_path)),
        front_margin,
        art_bottom,
        width=trim_w - 2 * safe,
        height=art_h,
        preserveAspectRatio=True,
        anchor="c",
        mask="auto",
    )

    age = plan["age_range"]
    pdf.setFillColor(palette["ink"])
    pdf.setFont(design["fonts"]["bold"], 7)
    pdf.drawString(front_margin, trim_y + safe / 2, f"AGES {age['min_age']}-{age['max_age']}")
    pdf.drawCentredString(front_x + trim_w / 2, trim_y + safe / 2,
                          plan["category"].replace("_", " ").upper())
    pdf.setFillColor(palette["primary"])
    pdf.setFont(design["fonts"]["bold"], 6.5)
    pdf.drawRightString(front_x + trim_w - safe, trim_y + safe / 2, BRAND_NAME)

    if spine_w >= 7 * mm:
        pdf.saveState()
        pdf.translate(spine_x + spine_w / 2, trim_y + trim_h / 2)
        pdf.rotate(90)
        pdf.setFillColor(colors.white)
        pdf.setFont(design["fonts"]["bold"], min(9, max(5, spine_w / mm)))
        pdf.drawCentredString(0, -2, plan["title"][:48])
        pdf.restoreState()

    pdf.setFillColor(colors.HexColor("#8A2525"))
    pdf.setFont(design["fonts"]["bold"], 6)
    pdf.drawCentredString(page_w / 2, 2 * mm, "FULL-WRAP LAYOUT PROOF — NOT PRINT READY")
    pdf.showPage()
    pdf.save()
    return target
