from __future__ import annotations

import json
from pathlib import Path

import pytest

from brightsprout.generators.additional_books import create_life_skills_plan, create_picture_book_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.math_workbooks import create_math_workbook_plan
from PIL import Image
from pypdf import PdfReader
from brightsprout.book_types import BookPlanError
from brightsprout.review_package import (
    ReviewPackageError,
    build_review_package,
    validate_review_package,
)


def test_build_review_package_contains_paired_pdfs_and_explicit_release_gates(tmp_path: Path):
    plan = create_life_skills_plan(tmp_path / "life-skills.json")
    package_dir = tmp_path / "review-package"
    archive = build_review_package(plan, package_dir)

    assert archive.is_file()
    report = validate_review_package(package_dir)
    assert report["passed"] is True
    assert report["commercially_ready"] is False
    assert report["files_checked"] >= 6
    assert (package_dir / "editorial-quality-report.json").is_file()
    assert (package_dir / "artwork-preflight-report.json").is_file()

    manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
    assert manifest["package_status"] == "review_draft_not_print_ready"
    assert manifest["release_gates"]["illustration_quality"] == "blocked_missing_artwork"
    assert manifest["illustration_pages_missing_assets"] == manifest["interior_page_count"]
    assert manifest["release_gates"]["printer_specific_preflight"] == "not_completed"


def test_review_package_detects_modified_output(tmp_path: Path):
    plan = create_life_skills_plan(tmp_path / "life-skills.json")
    package_dir = tmp_path / "review-package"
    build_review_package(plan, package_dir)

    interior = next((package_dir / "interiors").glob("*-interior.pdf"))
    interior.write_bytes(interior.read_bytes() + b"tampered")

    with pytest.raises(ReviewPackageError, match="Checksum mismatch"):
        validate_review_package(package_dir)


def test_review_package_rejects_manifest_marked_commercially_ready(tmp_path: Path):
    plan = create_life_skills_plan(tmp_path / "life-skills.json")
    package_dir = tmp_path / "review-package"
    build_review_package(plan, package_dir)

    manifest_path = package_dir / "package-manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["commercially_ready"] = True
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ReviewPackageError, match="must never be marked commercially ready"):
        validate_review_package(package_dir)



def test_review_manifest_blocks_missing_picture_book_illustrations(tmp_path: Path):
    plan = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    package_dir = tmp_path / "picture-review"
    build_review_package(plan, package_dir)

    manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
    assert manifest["illustration_required_pages"] == 12
    assert manifest["illustration_pages_with_assets"] == 0
    assert manifest["illustration_pages_missing_assets"] == 12
    assert manifest["release_gates"]["illustration_quality"] == "blocked_missing_artwork"



def test_review_manifest_does_not_claim_declared_but_missing_answer_key_passed(tmp_path: Path):
    plan_path = create_puzzle_book_plan(tmp_path / "puzzle.json")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["companion_edition"] = {"type": "answer_key", "title": "Answer key not yet generated"}
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    package_dir = tmp_path / "puzzle-review"
    build_review_package(plan_path, package_dir)

    manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
    assert manifest["release_gates"]["answer_key_integrity"] == "declared_not_generated"



def test_review_package_rejects_artwork_paths_outside_source_directory(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["pages"][0]["illustration_path"] = "../../outside.png"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(BookPlanError, match="must stay inside the book plan directory"):
        build_review_package(plan_path, tmp_path / "unsafe-review")



def test_review_package_carries_cover_artwork_into_self_contained_proof(tmp_path: Path):
    plan_path = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    cover_art = tmp_path / "cover.png"
    Image.new("RGB", (900, 1200), "#4B8F78").save(cover_art)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["cover_artwork_path"] = cover_art.name
    plan_path.write_text(json.dumps(plan), encoding="utf-8")

    package_dir = tmp_path / "cover-review"
    build_review_package(plan_path, package_dir)

    packaged_plan = json.loads((package_dir / "source-plan.json").read_text(encoding="utf-8"))
    packaged_art = package_dir / packaged_plan["cover_artwork_path"]
    assert packaged_art.is_file()
    cover_pdf = PdfReader(str(package_dir / "cover-design-proof.pdf"))
    assert len(cover_pdf.pages[0].images) >= 1
    manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
    assert any(item["kind"] == "illustration_asset" for item in manifest["files"])
