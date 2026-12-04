"""End-to-end paired colouring-book draft production.

This pipeline generates local procedural line art and colour references, runs
technical artwork preflight, assembles matching A5 PDFs and packages all
outputs. It intentionally does not claim artistic or commercial approval.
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
from brightsprout.procedural_art import render_book_plan
from brightsprout.quality import write_quality_report


class ColouringPipelineError(ValueError):
    """Raised when paired colouring-book production fails a quality gate."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_colouring_book(plan_path: str | Path, output_dir: str | Path) -> Path:
    """Build a complete technical draft package from a 36+ page story plan."""
    source = Path(plan_path).resolve()
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    plan_copy = destination / "source-plan.json"
    shutil.copy2(source, plan_copy)

    try:
        manifest_path = render_book_plan(plan_copy, destination / "artwork")
        report_path = destination / "artwork-quality-report.json"
        report = write_quality_report(manifest_path, report_path)
        if not report.get("passed"):
            raise ColouringPipelineError(
                f"Artwork technical preflight failed on pages: {', '.join(report.get('failed_page_ids', []))}"
            )
        manifest = load_manifest(manifest_path)
        original_pdf, solution_pdf = build_pair(manifest_path, destination / "editions")
        validate_pdf_pair(original_pdf, solution_pdf, len(manifest["pages"]))
    except (ProductionError, OSError, ValueError) as exc:
        if isinstance(exc, ColouringPipelineError):
            raise
        raise ColouringPipelineError(str(exc)) from exc

    files = [
        plan_copy,
        manifest_path,
        report_path,
        original_pdf,
        solution_pdf,
        *sorted((destination / "artwork" / "assets").glob("*.png")),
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
        "artwork_method": manifest.get("artwork_provenance", {}).get("method"),
        "artwork_technical_preflight": "passed",
        "artistic_quality_assessed": False,
        "commercially_ready": False,
        "print_ready": False,
        "release_blockers": [
            "Procedural artwork has not passed artistic/editorial review.",
            "Cover artwork and printer-specific full-wrap dimensions are not included.",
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
    original = root / summary["editions"]["original"]
    solution = root / summary["editions"]["solution"]
    validate_pdf_pair(original, solution, summary["page_count"])
    return {
        "book_id": summary["book_id"],
        "title": summary["title"],
        "pages": summary["page_count"],
        "commercially_ready": False,
        "passed": True,
    }
