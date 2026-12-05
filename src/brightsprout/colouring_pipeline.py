"""End-to-end paired colouring-book draft production.

This pipeline generates paired fal.ai line art and colour references, runs
technical artwork preflight, assembles matching A5 PDFs and packages all outputs. It intentionally does not claim artistic or commercial approval.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from brightsprout.production import ProductionError, build_pair, load_manifest, validate_pdf_pair
from brightsprout.image_generation import ImageGenerationError, generate_colouring_artwork, generate_cover_artwork
from brightsprout.book_types import load_and_validate_book_plan
from brightsprout.design_system import render_cover_pdf


class ColouringPipelineError(ValueError):
    """Raised when paired colouring-book production fails a quality gate."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_colouring_book(plan_path: str | Path, output_dir: str | Path) -> Path:
    """Build paired fal.ai-illustrated colouring editions from a validated 36+ page plan.

    Tests must mock the image provider. Production calls require FAL_KEY and remain
    subject to the configured per-book image-cost cap.
    """
    source = Path(plan_path).resolve()
    destination = Path(output_dir).resolve()
    try:
        plan = load_and_validate_book_plan(source)
        if plan["category"] != "colouring":
            raise ColouringPipelineError("build-colouring-book requires a plan with category='colouring'.")
        if len(plan["pages"]) < 36:
            raise ColouringPipelineError("Commercial colouring-book plans must contain at least 36 interior pages.")
        book_id = plan["book_id"]
        if Path(book_id).name != book_id or book_id in {".", ".."} or "/" in book_id or "\\" in book_id:
            raise ColouringPipelineError("book_id must be a safe filename component.")
        destination.mkdir(parents=True, exist_ok=True)
        plan_copy = destination / "source-plan.json"
        shutil.copy2(source, plan_copy)

        generation_path = generate_colouring_artwork(
            plan_copy, destination / "artwork", max_pages=len(plan["pages"]), max_estimated_cost_usd=1.95,
        )
        cover_art_path = generate_cover_artwork(
            plan_copy, destination / "artwork", max_estimated_cost_usd=0.05,
        )
        plan["cover_artwork_path"] = cover_art_path.relative_to(destination).as_posix()
        plan["cover_artwork_status"] = "generated_pending_visual_editorial_review"
        plan_copy.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        generated = json.loads(generation_path.read_text(encoding="utf-8"))
        if generated.get("artwork_status") != "technical_checks_passed_pending_visual_editorial_review":
            raise ColouringPipelineError("Generated colouring artwork has not passed its technical checks.")
        if len(generated.get("assets", [])) != len(plan["pages"]):
            raise ColouringPipelineError("Generated artwork count does not match the planned page count.")

        production_manifest = {
            "schema_version": 1,
            "book_id": book_id,
            "title": plan["title"],
            "book_type": "standard_coloring_or_activity",
            "pages": [
                {
                    "page_id": page["page_id"],
                    "scene_description": page.get("scene_description") or page.get("illustration_brief") or page.get("text", ""),
                    "original_art": next(item["line_art"] for item in generated["assets"] if item["page_id"] == page["page_id"]),
                    "solution_art": next(item["colour_reference"] for item in generated["assets"] if item["page_id"] == page["page_id"]),
                }
                for page in plan["pages"]
            ],
            "artwork_provenance": {"method": "fal.ai paired line-art generation and image editing"},
        }
        manifest_path = destination / "artwork" / "production-manifest.json"
        manifest_path.write_text(json.dumps(production_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest = load_manifest(manifest_path)

        report = {
            "schema_version": 1,
            "provider": generated["provider"],
            "model": generated["model"],
            "pages_checked": len(generated["assets"]),
            "passed": True,
            "artistic_quality_assessed": False,
            "page_results": [
                {"page_id": item["page_id"], "passed": True, **item["line_art_checks"]}
                for item in generated["assets"]
            ],
        }
        report_path = destination / "artwork-quality-report.json"
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        original_pdf, solution_pdf = build_pair(manifest_path, destination / "editions")
        cover_pdf = destination / "cover-design-proof.pdf"
        render_cover_pdf(plan_copy, cover_pdf)
        validate_pdf_pair(original_pdf, solution_pdf, len(manifest["pages"]))
        for pdf_path in (original_pdf, solution_pdf):
            reader = PdfReader(str(pdf_path))
            if any(len(page.images) < 1 for page in reader.pages):
                raise ColouringPipelineError(f"{pdf_path.name} contains a page without embedded artwork.")
    except (ProductionError, ImageGenerationError, OSError, ValueError, KeyError, StopIteration) as exc:
        if isinstance(exc, ColouringPipelineError):
            raise
        raise ColouringPipelineError(str(exc)) from exc

    files = [
        plan_copy,
        generation_path,
        cover_art_path.parent / "cover-artwork-manifest.json",
        manifest_path,
        report_path,
        cover_pdf,
        original_pdf,
        solution_pdf,
        *sorted((destination / "artwork").glob("*.png")),
    ]
    records = []
    for path in files:
        record: dict[str, Any] = {
            "path": path.relative_to(destination).as_posix(),
            "sha256": _sha256(path),
            "bytes": path.stat().st_size,
        }
        if path.suffix.lower() == ".pdf":
            record["page_count"] = len(PdfReader(str(path)).pages)
        records.append(record)

    summary = {
        "schema_version": 1,
        "book_id": manifest["book_id"],
        "title": manifest["title"],
        "page_count": len(manifest["pages"]),
        "editions": {
            "original": original_pdf.relative_to(destination).as_posix(),
            "solution": solution_pdf.relative_to(destination).as_posix(),
        },
        "cover_artwork": cover_art_path.relative_to(destination).as_posix(),
        "cover_design_proof": cover_pdf.relative_to(destination).as_posix(),
        "artwork_method": manifest.get("artwork_provenance", {}).get("method"),
        "artwork_technical_preflight": "passed",
        "artistic_quality_assessed": False,
        "commercially_ready": False,
        "print_ready": False,
        "release_blockers": [
            "Fal.ai-generated artwork has not passed artistic/editorial review.",
            "The cover is a front-cover design proof; a printer-specific full-wrap cover is not complete.",
            "Printer-specific colour, bleed, binding and production preflight are not complete.",
        ],
        "files": records,
    }
    summary_path = destination / "production-summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    archive = destination / f"{manifest['book_id']}-colouring-review-package.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in [summary_path, *files]:
            bundle.write(path, path.relative_to(destination).as_posix())
    validate_colouring_package(destination)
    return archive


def validate_colouring_package(package_dir: str | Path) -> dict[str, Any]:
    """Verify package checksums, page pairing and the explicit draft-only status."""
    root = Path(package_dir).resolve()
    summary_path = root / "production-summary.json"
    try:
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ColouringPipelineError(f"Could not read production summary: {exc}") from exc
    if summary.get("commercially_ready") is not False or summary.get("print_ready") is not False:
        raise ColouringPipelineError("Colouring review packages must remain blocked from commercial release")
    if summary.get("artwork_technical_preflight") != "passed" or summary.get("artistic_quality_assessed") is not False:
        raise ColouringPipelineError("Artwork review status is inconsistent")

    for record in summary.get("files", []):
        relative = Path(record["path"])
        path = (root / relative).resolve()
        if relative.is_absolute() or ".." in relative.parts or root not in path.parents or not path.is_file():
            raise ColouringPipelineError(f"Missing or unsafe package file: {relative}")
        if _sha256(path) != record["sha256"]:
            raise ColouringPipelineError(f"Checksum mismatch: {relative}")
    cover_art_relative = Path(summary.get("cover_artwork", ""))
    cover_proof_relative = Path(summary.get("cover_design_proof", ""))
    if (
        cover_art_relative.is_absolute() or ".." in cover_art_relative.parts
        or cover_proof_relative.is_absolute() or ".." in cover_proof_relative.parts
    ):
        raise ColouringPipelineError("Cover artwork and proof paths must remain inside the package.")
    cover_art = (root / cover_art_relative).resolve()
    cover_proof = (root / cover_proof_relative).resolve()
    if root not in cover_art.parents or root not in cover_proof.parents or not cover_art.is_file() or not cover_proof.is_file():
        raise ColouringPipelineError("Colouring package is missing its dedicated cover artwork or cover proof.")
    cover_reader = PdfReader(str(cover_proof))
    if len(cover_reader.pages) != 1 or not cover_reader.pages[0].images:
        raise ColouringPipelineError("Cover design proof does not embed the dedicated cover artwork.")
    original = root / summary["editions"]["original"]
    solution = root / summary["editions"]["solution"]
    validate_pdf_pair(original, solution, summary["page_count"])
    for pdf_path in (original, solution):
        reader = PdfReader(str(pdf_path))
        if any(len(page.images) < 1 for page in reader.pages):
            raise ColouringPipelineError(f"{pdf_path.name} contains a page without embedded artwork.")
    return {
        "book_id": summary["book_id"],
        "title": summary["title"],
        "pages": summary["page_count"],
        "commercially_ready": False,
        "passed": True,
    }
