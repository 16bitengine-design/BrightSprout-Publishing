from __future__ import annotations

import json
from pathlib import Path

import pytest

from brightsprout.commercial_release import CommercialReleaseError, build_commercial_release_package
from brightsprout.generators.math_workbooks import create_math_workbook_plan


def test_commercial_release_refuses_missing_human_approvals(tmp_path: Path):
    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    interior = tmp_path / "interior.pdf"
    cover = tmp_path / "cover.pdf"
    interior.write_bytes(b"placeholder interior")
    cover.write_bytes(b"placeholder cover")
    printer = tmp_path / "printer.json"
    printer.write_text(json.dumps({
        "printer_name": "Test printer profile",
        "binding": "perfect_bound",
        "trim_width_mm": 148,
        "trim_height_mm": 210,
        "bleed_mm": 3,
        "spine_width_mm": 5,
        "safe_margin_mm": 5,
    }), encoding="utf-8")
    signoffs = tmp_path / "signoffs.json"
    signoffs.write_text(json.dumps({
        "reviewer": "Reviewer",
        "approval_date": "2026-12-06",
        "approvals": {
            "editorial": False,
            "educational_accuracy": False,
            "safeguarding": False,
            "originality_and_rights": False,
            "visual_artwork": False,
            "printer_preflight": False,
        },
    }), encoding="utf-8")
    preflight = tmp_path / "preflight.json"
    preflight.write_text("{}", encoding="utf-8")

    with pytest.raises(CommercialReleaseError, match="human approvals"):
        build_commercial_release_package(
            plan, interior, cover, printer, signoffs, preflight, tmp_path / "release"
        )
