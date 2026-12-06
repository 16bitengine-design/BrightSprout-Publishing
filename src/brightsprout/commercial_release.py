"""Strict commercial release assembly.

This stage refuses to package a commercial release until human sign-offs,
final artwork, printer-specific dimensions and validated print PDFs are supplied.
It never creates or assumes approvals.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from brightsprout.book_types import load_and_validate_book_plan
from brightsprout.full_wrap_cover import validate_printer_cover_spec
from brightsprout.artwork_preflight import inspect_plan_artwork


class CommercialReleaseError(ValueError):
    """Raised when a book is not eligible for commercial release."""


REQUIRED_APPROVALS = (
    "editorial",
    "educational_accuracy",
    "safeguarding",
    "originality_and_rights",
    "visual_artwork",
    "printer_preflight",
)


def _digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.hexdigest()


def _safe_file(path_value: str | Path, label: str) -> Path:
    path = Path(path_value).resolve()
    if not path.is_file() or path.stat().st_size == 0:
        raise CommercialReleaseError(f"{label} is missing or empty: {path}")
    return path


def build_commercial_release_package(
    plan_path: str | Path,
    interior_pdf: str | Path,
    full_wrap_pdf: str | Path,
    printer_spec_path: str | Path,
    signoff_path: str | Path,
    pdf_preflight_report_path: str | Path,
    output_dir: str | Path,
) -> Path:
    """Assemble a traceable release ZIP only after all independent gates pass."""
    plan_file = _safe_file(plan_path, "Validated source plan")
    interior_file = _safe_file(interior_pdf, "Final interior PDF")
    cover_file = _safe_file(full_wrap_pdf, "Printer-profile full-wrap PDF")
    printer_file = _safe_file(printer_spec_path, "Printer specification")
    signoff_file = _safe_file(signoff_path, "Human approval record")
    preflight_file = _safe_file(pdf_preflight_report_path, "Printer PDF preflight report")
    plan = load_and_validate_book_plan(plan_file)
    spec = json.loads(printer_file.read_text(encoding="utf-8"))
    dimensions = validate_printer_cover_spec(plan, spec)
    approvals = json.loads(signoff_file.read_text(encoding="utf-8"))
    if not isinstance(approvals, dict):
        raise CommercialReleaseError("Human approval record must be a JSON object")
    if not str(approvals.get("reviewer", "")).strip() or not str(approvals.get("approval_date", "")).strip():
        raise CommercialReleaseError("Named reviewer and approval_date are required")
    decisions = approvals.get("approvals", {})
    missing = [name for name in REQUIRED_APPROVALS if decisions.get(name) is not True]
    if missing:
        raise CommercialReleaseError(
            "Commercial release is blocked until these human approvals are explicitly true: "
            + ", ".join(missing)
        )
    preflight = json.loads(preflight_file.read_text(encoding="utf-8"))
    if not isinstance(preflight, dict) or preflight.get("preflight_passed") is not True:
        raise CommercialReleaseError("Printer PDF preflight report must explicitly record preflight_passed: true")
    if not all(str(preflight.get(key, "")).strip() for key in ("tool", "profile", "reviewer", "checked_at")):
        raise CommercialReleaseError("PDF preflight report must identify its tool, profile, reviewer and check date")
    checked_files = preflight.get("checked_files", {})
    if checked_files.get(interior_file.name) != _digest(interior_file) or checked_files.get(cover_file.name) != _digest(cover_file):
        raise CommercialReleaseError("PDF preflight report checksums do not match the supplied final PDFs")
    artwork_report = inspect_plan_artwork(plan, plan_file.parent)
    if not artwork_report["passed"]:
        raise CommercialReleaseError("Technical artwork preflight failed: " + "; ".join(artwork_report["blockers"][:5]))

    interior_reader = PdfReader(str(interior_file))
    if len(interior_reader.pages) != len(plan["pages"]):
        raise CommercialReleaseError(
            f"Interior PDF has {len(interior_reader.pages)} pages; plan requires {len(plan['pages'])}"
        )
    trim_width = dimensions["trim_width_mm"] * 72 / 25.4
    trim_height = dimensions["trim_height_mm"] * 72 / 25.4
    for number, page in enumerate(interior_reader.pages, start=1):
        box = page.mediabox
        if abs(float(box.width) - trim_width) > 1 or abs(float(box.height) - trim_height) > 1:
            raise CommercialReleaseError(f"Interior page {number} does not match printer trim dimensions")
        profile = __import__("brightsprout.book_types", fromlist=["BOOK_PROFILES"]).BOOK_PROFILES[plan["category"]]
        if profile["illustration"] in {"essential", "recommended"} and not page.images:
            raise CommercialReleaseError(f"Required illustration is not embedded in interior page {number}")
    cover_reader = PdfReader(str(cover_file))
    if len(cover_reader.pages) != 1:
        raise CommercialReleaseError("Full-wrap cover PDF must contain exactly one page")
    cover_box = cover_reader.pages[0].mediabox
    expected_width = dimensions["wrap_width_mm"] * 72 / 25.4
    expected_height = dimensions["wrap_height_mm"] * 72 / 25.4
    if abs(float(cover_box.width) - expected_width) > 1 or abs(float(cover_box.height) - expected_height) > 1:
        raise CommercialReleaseError("Full-wrap PDF dimensions do not match the supplied printer profile")
    if not cover_reader.pages[0].images:
        raise CommercialReleaseError("Final full-wrap cover PDF must embed the approved cover artwork")
    if "NOT PRINT READY" in (cover_reader.pages[0].extract_text() or "").upper():
        raise CommercialReleaseError("Cover still contains a proof-only warning; obtain printer-approved final artwork")

    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    files = []
    for label, path in (
        ("source_plan", plan_file),
        ("interior_pdf", interior_file),
        ("full_wrap_cover_pdf", cover_file),
        ("printer_specification", printer_file),
        ("human_signoffs", signoff_file),
        ("printer_pdf_preflight_report", preflight_file),
    ):
        target = destination / path.name
        if path != target:
            target.write_bytes(path.read_bytes())
        files.append({
            "kind": label,
            "path": target.name,
            "bytes": target.stat().st_size,
            "sha256": _digest(target),
        })
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "release_status": "commercial_release_package_assembled",
        "commercially_ready": True,
        "book_id": plan["book_id"],
        "title": plan["title"],
        "category": plan["category"],
        "age_range": plan["age_range"],
        "printer": spec["printer_name"],
        "binding": spec["binding"],
        "trim_mm": [dimensions["trim_width_mm"], dimensions["trim_height_mm"]],
        "bleed_mm": dimensions["bleed_mm"],
        "spine_width_mm": dimensions["spine_width_mm"],
        "interior_pages": len(plan["pages"]),
        "human_approvals": decisions,
        "pdf_preflight": {
            "tool": preflight["tool"],
            "profile": preflight["profile"],
            "reviewer": preflight["reviewer"],
            "checked_at": preflight["checked_at"],
            "passed": True,
        },
        "technical_artwork_preflight": artwork_report,
        "approved_by": approvals["reviewer"],
        "approval_date": approvals["approval_date"],
        "files": files,
    }
    manifest_path = destination / "commercial-release-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    archive = destination / f"{plan['book_id']}-commercial-release.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(manifest_path, manifest_path.name)
        for item in files:
            bundle.write(destination / item["path"], item["path"])
    return archive
