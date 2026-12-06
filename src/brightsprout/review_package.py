"""Reproducible review-package assembly and integrity validation.

A review package is deliberately not a commercial release. It contains a
validated source plan, interior review PDFs, a cover design proof and a
checksum manifest. Artwork, editorial and printer-specific gates remain open.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from brightsprout.book_types import BOOK_PROFILES, load_and_validate_book_plan
from brightsprout.design_system import render_cover_pdf
from brightsprout.layout_renderer import render_book_pdfs
from brightsprout.editorial_quality import inspect_editorial_quality
from brightsprout.artwork_preflight import inspect_plan_artwork


class ReviewPackageError(ValueError):
    """Raised when a review package is incomplete or its contents changed."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_review_package(plan_path: str | Path, output_dir: str | Path) -> Path:
    """Build a self-contained review package and ZIP archive for a validated plan."""
    source = Path(plan_path).resolve()
    plan = load_and_validate_book_plan(source)
    destination = Path(output_dir).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    editorial_report = inspect_editorial_quality(plan)
    editorial_report_path = destination / "editorial-quality-report.json"
    editorial_report_path.write_text(
        json.dumps(editorial_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if not editorial_report["passed"]:
        # Preserve a diagnostic package, but never let automated content defects
        # disappear behind a successful PDF render.
        editorial_blocked = True
    else:
        editorial_blocked = False

    artwork_report = inspect_plan_artwork(plan, source.parent)
    artwork_report_path = destination / "artwork-preflight-report.json"
    artwork_report_path.write_text(
        json.dumps(artwork_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    source_copy = destination / "source-plan.json"
    asset_files: list[Path] = []
    for page in plan["pages"]:
        artwork = page.get("illustration_path") or page.get("artwork_path")
        if not artwork:
            continue
        relative_asset = Path(artwork)
        if relative_asset.is_absolute() or ".." in relative_asset.parts:
            raise ValueError(f"Unsafe attached illustration path: {artwork}")
        asset_source = (source.parent / relative_asset).resolve()
        if source.parent not in asset_source.parents or not asset_source.is_file():
            raise ValueError(f"Missing or unsafe attached illustration asset: {artwork}")
        asset_dir = destination / "artwork_assets"
        asset_dir.mkdir(parents=True, exist_ok=True)
        safe_page_id = re.sub(r"[^A-Za-z0-9_-]+", "-", str(page["page_id"]))
        asset_target = asset_dir / f"{safe_page_id}{asset_source.suffix.lower()}"
        shutil.copy2(asset_source, asset_target)
        page["illustration_path"] = asset_target.relative_to(destination).as_posix()
        page.pop("artwork_path", None)
        asset_files.append(asset_target)

    cover_art = plan.get("cover_artwork_path")
    if cover_art:
        relative_cover_art = Path(str(cover_art))
        if relative_cover_art.is_absolute() or ".." in relative_cover_art.parts:
            raise ValueError(f"Unsafe cover artwork path: {cover_art}")
        cover_source = (source.parent / relative_cover_art).resolve()
        if source.parent not in cover_source.parents or not cover_source.is_file():
            raise ValueError(f"Missing or unsafe cover artwork asset: {cover_art}")
        asset_dir = destination / "artwork_assets"
        asset_dir.mkdir(parents=True, exist_ok=True)
        cover_target = asset_dir / f"cover-artwork{cover_source.suffix.lower()}"
        shutil.copy2(cover_source, cover_target)
        plan["cover_artwork_path"] = cover_target.relative_to(destination).as_posix()
        asset_files.append(cover_target)

    source_copy.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    interior_dir = destination / "interiors"
    interior_pdfs = render_book_pdfs(source_copy, interior_dir)
    cover_path = destination / "cover-design-proof.pdf"
    render_cover_pdf(source_copy, cover_path)

    files: list[dict[str, Any]] = []
    for path in [source_copy, cover_path, *interior_pdfs, *asset_files, editorial_report_path, artwork_report_path]:
        relative = path.relative_to(destination).as_posix()
        record: dict[str, Any] = {
            "path": relative,
            "sha256": _sha256(path),
            "bytes": path.stat().st_size,
            "kind": "source_plan" if path == source_copy else "cover_design_proof" if path == cover_path else "illustration_asset" if path in asset_files else "interior_review_pdf",
        }
        if path.suffix.lower() == ".pdf":
            record["page_count"] = len(PdfReader(str(path)).pages)
        files.append(record)

    illustration_profile = BOOK_PROFILES[plan["category"]]["illustration"]
    if illustration_profile in {"essential", "recommended"}:
        required_illustration_pages = list(plan["pages"])
    else:
        required_illustration_pages = [
            page for page in plan["pages"]
            if (
                page.get("illustration_required")
                or page.get("scene_description")
                or page.get("illustration_brief")
                or page.get("visual_description")
                or page.get("artwork_brief")
                or page.get("illustration_prompt")
                or page.get("illustration_path")
                or page.get("artwork_path")
            )
        ]
    attached_illustration_pages = [
        page for page in required_illustration_pages
        if page.get("illustration_path") or page.get("artwork_path")
    ]
    missing_illustration_count = len(required_illustration_pages) - len(attached_illustration_pages)

    # Prove that each attached page asset is present inside the actual interior
    # PDF. A neighbouring PNG file is not evidence of illustrated page coverage.
    interior_reader = PdfReader(str(interior_pdfs[0]))
    embedded_illustration_pages = 0
    for index, page in enumerate(plan["pages"]):
        if not (page.get("illustration_path") or page.get("artwork_path")):
            continue
        if index >= len(interior_reader.pages) or not interior_reader.pages[index].images:
            raise ReviewPackageError(
                f"Illustration for page {page.get('page_id', index + 1)} was not embedded in the interior PDF"
            )
        embedded_illustration_pages += 1

    artwork_provenance = plan.get("artwork_provenance") or {}
    if not required_illustration_pages:
        illustration_gate = "not_required"
    elif missing_illustration_count:
        illustration_gate = "blocked_missing_artwork"
    elif "procedural" in str(artwork_provenance.get("method", "")).lower():
        illustration_gate = "blocked_procedural_art_pending_visual_review"
    else:
        illustration_gate = "not_verified"

    manifest = {
        "schema_version": 1,
        "book_id": plan["book_id"],
        "title": plan["title"],
        "category": plan["category"],
        "age_range": plan["age_range"],
        "trim_size": plan.get("trim_size", "A5"),
        "interior_page_count": len(plan["pages"]),
        "illustration_required_pages": len(required_illustration_pages),
        "illustration_pages_with_assets": len(attached_illustration_pages),
        "illustration_pages_with_embedded_images": embedded_illustration_pages,
        "illustration_pages_missing_assets": missing_illustration_count,
        "artwork_provenance": artwork_provenance,
        "companion_page_count": len((plan.get("companion_edition") or {}).get("pages", [])),
        "package_status": "review_draft_not_print_ready",
        "commercially_ready": False,
        "release_gates": {
            "plan_structure": "passed",
            "answer_key_integrity": ("passed_by_plan_validator" if (plan.get("companion_edition") or {}).get("pages") else "declared_not_generated" if plan.get("companion_edition") else "not_applicable"),
            "illustration_quality": illustration_gate,
            "automated_editorial_preflight": "blocked" if editorial_blocked else "passed_human_review_still_required",
            "technical_artwork_preflight": "blocked" if not artwork_report["passed"] else "passed_visual_review_still_required",
            "editorial_review": "not_completed",
            "educational_or_safety_review": "automated_preflight_blocked" if editorial_blocked else "not_completed_human_review_required",
            "printer_specific_preflight": "not_completed",
            "full_wrap_cover": "not_created_cover_is_front_design_proof_only",
        },
        "editorial_report_path": "editorial-quality-report.json",
        "artwork_report_path": "artwork-preflight-report.json",
        "files": files,
    }
    manifest_path = destination / "package-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    archive = destination / f"{plan['book_id']}-review-package.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in [manifest_path, *[destination / item["path"] for item in files]]:
            bundle.write(path, path.relative_to(destination).as_posix())
    validate_review_package(destination)
    return archive


def validate_review_package(package_dir: str | Path) -> dict[str, Any]:
    """Verify file checksums, PDF page counts and the non-release draft status."""
    root = Path(package_dir).resolve()
    manifest_path = root / "package-manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ReviewPackageError(f"Could not read package manifest: {exc}") from exc
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("files"), list):
        raise ReviewPackageError("Unsupported or incomplete review package manifest")
    if manifest.get("commercially_ready") is not False or manifest.get("package_status") != "review_draft_not_print_ready":
        raise ReviewPackageError("Review packages must never be marked commercially ready")

    checked = 0
    for record in manifest["files"]:
        relative = Path(record.get("path", ""))
        if relative.is_absolute() or ".." in relative.parts:
            raise ReviewPackageError("Package file paths must remain inside the package directory")
        path = (root / relative).resolve()
        if root not in path.parents or not path.is_file():
            raise ReviewPackageError(f"Missing or unsafe package file: {relative}")
        if _sha256(path) != record.get("sha256"):
            raise ReviewPackageError(f"Checksum mismatch: {relative}")
        if path.suffix.lower() == ".pdf":
            actual_pages = len(PdfReader(str(path)).pages)
            if actual_pages != record.get("page_count"):
                raise ReviewPackageError(f"PDF page-count mismatch: {relative}")
        checked += 1
    if checked == 0:
        raise ReviewPackageError("Review package contains no files")
    editorial_path = manifest.get("editorial_report_path")
    if not editorial_path:
        raise ReviewPackageError("Review package is missing its editorial quality report")
    editorial_file = (root / editorial_path).resolve()
    if root not in editorial_file.parents or not editorial_file.is_file():
        raise ReviewPackageError("Editorial quality report is missing or unsafe")
    editorial = json.loads(editorial_file.read_text(encoding="utf-8"))
    if editorial.get("passed") is not True and manifest.get("release_gates", {}).get("automated_editorial_preflight") != "blocked":
        raise ReviewPackageError("Editorial blockers must remain visible as a blocked release gate")
    artwork_report_path = manifest.get("artwork_report_path")
    if not artwork_report_path:
        raise ReviewPackageError("Review package is missing its technical artwork preflight report")
    artwork_report_file = (root / artwork_report_path).resolve()
    if root not in artwork_report_file.parents or not artwork_report_file.is_file():
        raise ReviewPackageError("Technical artwork preflight report is missing or unsafe")
    artwork_report = json.loads(artwork_report_file.read_text(encoding="utf-8"))
    if artwork_report.get("passed") is not True and manifest.get("release_gates", {}).get("technical_artwork_preflight") != "blocked":
        raise ReviewPackageError("Technical artwork blockers must remain visible as a blocked release gate")
    embedded = manifest.get("illustration_pages_with_embedded_images")
    attached = manifest.get("illustration_pages_with_assets")
    if embedded is None or embedded != attached:
        raise ReviewPackageError(
            "Illustration coverage mismatch: every attached page illustration must be embedded in the interior PDF"
        )
    if manifest.get("illustration_pages_missing_assets", 0) > 0:
        if manifest.get("release_gates", {}).get("illustration_quality") != "blocked_missing_artwork":
            raise ReviewPackageError("Missing illustration assets must block the illustration release gate")
    return {
        "book_id": manifest["book_id"],
        "title": manifest["title"],
        "files_checked": checked,
        "commercially_ready": False,
        "passed": True,
    }
