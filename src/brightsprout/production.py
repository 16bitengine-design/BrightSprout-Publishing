"""Manifest validation, artwork quality gates and paired A5 PDF production."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

A5 = (148 * 72 / 25.4, 210 * 72 / 25.4)
REQUIRED_STORY_BEATS = {
    "beginning_and_setting",
    "introduction_of_main_characters",
    "important_events_and_decisions",
    "climax_or_turning_point",
    "resolution_and_ending",
}
STANDARD_PRICES_UGX = {"original": 8000, "solution": 10000}


class ProductionError(ValueError):
    """Raised when a book manifest or its assets fail production checks."""


def _is_colour(image: Image.Image) -> bool:
    """Detect per-pixel chroma rather than unequal average channel brightness."""
    red, green, blue = image.convert("RGB").split()
    rg = ImageChops.difference(red, green).point(lambda value: 255 if value > 12 else 0)
    gb = ImageChops.difference(green, blue).point(lambda value: 255 if value > 12 else 0)
    differing = ImageChops.lighter(rg, gb)
    chromatic_pixels = differing.histogram()[255]
    return chromatic_pixels / max(1, image.width * image.height) > 0.005


def load_manifest(path: str | Path) -> dict[str, Any]:
    manifest_path = Path(path)
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_manifest(data, manifest_path.resolve().parent)
    return data


def validate_manifest(data: dict[str, Any], base_dir: Path) -> None:
    if data.get("schema_version") != 1 or not data.get("title") or not data.get("book_id"):
        raise ProductionError("schema_version 1, book_id and title are required")
    kind = data.get("book_type")
    if kind not in {"standard_coloring_or_activity", "fairy_tale_or_folktale"}:
        raise ProductionError("Unsupported book_type")
    pages = data.get("pages")
    if not isinstance(pages, list) or len(pages) < 36:
        raise ProductionError("Every book must contain at least 36 interior pages")
    ids = [page.get("page_id") for page in pages]
    if None in ids or len(ids) != len(set(ids)):
        raise ProductionError("Every page needs a unique page_id")

    if kind == "fairy_tale_or_folktale":
        missing = REQUIRED_STORY_BEATS - set(data.get("story_beats", []))
        if missing:
            raise ProductionError("Story is incomplete; missing beats: " + ", ".join(sorted(missing)))
        covered = {page.get("story_beat") for page in pages}
        uncovered = REQUIRED_STORY_BEATS - covered
        if uncovered:
            raise ProductionError("No illustrated pages cover story beats: " + ", ".join(sorted(uncovered)))
        prices = data.get("pricing_ugx", {})
        for edition, floor in STANDARD_PRICES_UGX.items():
            if not isinstance(prices.get(edition), int) or prices[edition] <= floor:
                raise ProductionError(f"Premium {edition} price must exceed UGX {floor}")

        coverage = data.get("character_coverage", {})
        missing_characters = coverage.get("missing_species", [])
        if missing_characters:
            raise ProductionError("Story characters missing from all illustrations: " + ", ".join(missing_characters))

    original_hashes: set[str] = set()
    solution_hashes: set[str] = set()
    for page in pages:
        page_characters = page.get("characters")
        if page_characters is not None and (
            not isinstance(page_characters, list) or not page_characters or len(page_characters) > 3
        ):
            raise ProductionError(f"Page {page.get('page_id')}: illustration cast must contain 1 to 3 characters")
        if not page.get("scene_description"):
            raise ProductionError(f"Page {page.get('page_id')}: scene_description is required")
        for edition, key, seen, expected in (
            ("original", "original_art", original_hashes, "monochrome"),
            ("solution", "solution_art", solution_hashes, "colour"),
        ):
            asset = base_dir / page.get(key, "")
            if not asset.is_file():
                raise ProductionError(f"Page {page.get('page_id')}: missing {key}: {asset}")
            try:
                with Image.open(asset) as image:
                    image.verify()
                with Image.open(asset) as image:
                    if image.width < 100 or image.height < 100:
                        raise ProductionError(f"{asset}: artwork resolution is too small")
                    classification = "colour" if _is_colour(image) else "monochrome"
                    if classification != expected:
                        raise ProductionError(f"{asset}: {edition} artwork must be {expected}")
                digest = hashlib.sha256(asset.read_bytes()).hexdigest()
                if digest in seen:
                    raise ProductionError(f"{asset}: duplicate {edition} artwork detected")
                seen.add(digest)
            except ProductionError:
                raise
            except Exception as exc:
                raise ProductionError(f"Invalid image asset {asset}: {exc}") from exc


def _draw_edition(manifest: dict[str, Any], base_dir: Path, edition: str, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output), pagesize=A5, pageCompression=1)
    width, height = A5
    margin = 28
    for number, page in enumerate(manifest["pages"], start=1):
        with Image.open(base_dir / page[f"{edition}_art"]) as source:
            source = source.convert("RGB")
            iw, ih = source.size
            max_w, max_h = width - 2 * margin, height - 2 * margin - 18
            scale = min(max_w / iw, max_h / ih)
            draw_w, draw_h = iw * scale, ih * scale
            x, y = (width - draw_w) / 2, margin + 18 + (max_h - draw_h) / 2
            pdf.drawImage(ImageReader(source), x, y, draw_w, draw_h, preserveAspectRatio=True, mask="auto")
        pdf.setFont("Helvetica", 8)
        pdf.drawCentredString(width / 2, 14, str(number))
        pdf.showPage()
    pdf.save()


def validate_pdf_pair(original: Path, solution: Path, expected_pages: int) -> None:
    from pypdf import PdfReader

    for path in (original, solution):
        reader = PdfReader(str(path))
        if len(reader.pages) != expected_pages:
            raise ProductionError(f"{path.name}: expected {expected_pages} pages, found {len(reader.pages)}")
        for page in reader.pages:
            box = page.mediabox
            if abs(float(box.width) - A5[0]) > 1 or abs(float(box.height) - A5[1]) > 1:
                raise ProductionError(f"{path.name}: page is not A5")


def build_pair(manifest_path: str | Path, output_dir: str | Path) -> tuple[Path, Path]:
    manifest_path = Path(manifest_path).resolve()
    manifest = load_manifest(manifest_path)
    output = Path(output_dir)
    original = output / f"{manifest['book_id']}-original.pdf"
    solution = output / f"{manifest['book_id']}-solution.pdf"
    _draw_edition(manifest, manifest_path.parent, "original", original)
    _draw_edition(manifest, manifest_path.parent, "solution", solution)
    validate_pdf_pair(original, solution, len(manifest["pages"]))
    return original, solution
