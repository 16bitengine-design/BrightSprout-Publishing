"""Manifest validation and paired A5 PDF production."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

A5 = (148 * 72 / 25.4, 210 * 72 / 25.4)
REQUIRED_STORY_BEATS = {"beginning_and_setting", "introduction_of_main_characters", "important_events_and_decisions", "climax_or_turning_point", "resolution_and_ending"}
STANDARD_PRICES_UGX = {"original": 8000, "solution": 10000}

class ProductionError(ValueError):
    """Raised when a book manifest or its artwork fails production checks."""

def load_manifest(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_manifest(data, path.resolve().parent)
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
    ids = [p.get("page_id") for p in pages]
    if None in ids or len(ids) != len(set(ids)):
        raise ProductionError("Every page needs a unique page_id")
    if kind == "fairy_tale_or_folktale":
        missing = REQUIRED_STORY_BEATS - set(data.get("story_beats", []))
        if missing:
            raise ProductionError("Story is incomplete; missing beats: " + ", ".join(sorted(missing)))
        prices = data.get("pricing_ugx", {})
        for edition, floor in STANDARD_PRICES_UGX.items():
            if not isinstance(prices.get(edition), int) or prices[edition] <= floor:
                raise ProductionError(f"Premium {edition} price must exceed UGX {floor}")
    for page in pages:
        for key in ("original_art", "solution_art"):
            asset = base_dir / page.get(key, "")
            if not asset.is_file():
                raise ProductionError(f"Page {page.get('page_id')}: missing {key}: {asset}")
            try:
                with Image.open(asset) as img:
                    img.verify()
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
    out = Path(output_dir)
    original, solution = out / f"{manifest['book_id']}-original.pdf", out / f"{manifest['book_id']}-solution.pdf"
    _draw_edition(manifest, manifest_path.parent, "original", original)
    _draw_edition(manifest, manifest_path.parent, "solution", solution)
    validate_pdf_pair(original, solution, len(manifest["pages"]))
    return original, solution
