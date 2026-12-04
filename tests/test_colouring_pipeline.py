from __future__ import annotations

import json
from pathlib import Path

from pypdf import PdfReader

from brightsprout.colouring_pipeline import build_colouring_book, validate_colouring_package
from brightsprout.generators.additional_books import create_fairy_tale_plan


def test_full_colouring_pipeline_builds_paired_a5_pdfs_and_review_archive(tmp_path: Path):
    plan = create_fairy_tale_plan(
        tmp_path / "river-story.json",
        title="The River Friends",
        hero="elephant",
        age_band="5-7",
        pages=36,
    )
    package_dir = tmp_path / "colouring-package"
    archive = build_colouring_book(plan, package_dir)

    assert archive.is_file()
    report = validate_colouring_package(package_dir)
    assert report["passed"] is True
    assert report["commercially_ready"] is False
    assert report["pages"] >= 36

    summary = json.loads((package_dir / "production-summary.json").read_text(encoding="utf-8"))
    assert summary["artwork_technical_preflight"] == "passed"
    assert summary["artistic_quality_assessed"] is False
    original = PdfReader(str(package_dir / summary["editions"]["original"]))
    solution = PdfReader(str(package_dir / summary["editions"]["solution"]))
    assert len(original.pages) == len(solution.pages) == report["pages"]
