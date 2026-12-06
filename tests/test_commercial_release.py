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


def test_commercial_release_builds_a_traceable_package_when_every_gate_passes(tmp_path: Path):
    import hashlib

    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from PIL import Image

    plan = create_math_workbook_plan(tmp_path / "math.json", pages=8)
    printer_data = {
        "printer_name": "Verified test printer",
        "binding": "perfect_bound",
        "trim_width_mm": 148,
        "trim_height_mm": 210,
        "bleed_mm": 3,
        "spine_width_mm": 5,
        "safe_margin_mm": 5,
    }
    printer = tmp_path / "printer.json"
    printer.write_text(json.dumps(printer_data), encoding="utf-8")

    interior = tmp_path / "final-interior.pdf"
    pdf = canvas.Canvas(str(interior), pagesize=(148 * mm, 210 * mm))
    for _ in range(8):
        pdf.drawString(30, 30, "Final interior page")
        pdf.showPage()
    pdf.save()

    cover_image = tmp_path / "approved-cover.png"
    Image.new("RGB", (900, 1200), "#4B8F78").save(cover_image)
    cover = tmp_path / "final-full-wrap-cover.pdf"
    wrap_width = (2 * 148 + 5 + 6) * mm
    wrap_height = (210 + 6) * mm
    pdf = canvas.Canvas(str(cover), pagesize=(wrap_width, wrap_height))
    pdf.drawImage(str(cover_image), 20, 20, width=100, height=140)
    pdf.showPage()
    pdf.save()

    approvals = tmp_path / "signoffs.json"
    approvals.write_text(json.dumps({
        "reviewer": "Qualified reviewer",
        "approval_date": "2026-12-06",
        "approvals": {
            "editorial": True,
            "educational_accuracy": True,
            "safeguarding": True,
            "originality_and_rights": True,
            "visual_artwork": True,
            "printer_preflight": True,
        },
    }), encoding="utf-8")
    preflight = tmp_path / "pdf-preflight.json"
    preflight.write_text(json.dumps({
        "tool": "Printer preflight tool",
        "profile": "Verified test profile",
        "preflight_passed": True,
        "reviewer": "Print technician",
        "checked_at": "2026-12-06",
        "checked_files": {
            interior.name: hashlib.sha256(interior.read_bytes()).hexdigest(),
            cover.name: hashlib.sha256(cover.read_bytes()).hexdigest(),
        },
    }), encoding="utf-8")

    archive = build_commercial_release_package(
        plan, interior, cover, printer, approvals, preflight, tmp_path / "release"
    )
    assert archive.is_file()
    manifest = json.loads((tmp_path / "release" / "commercial-release-manifest.json").read_text(encoding="utf-8"))
    assert manifest["commercially_ready"] is True
    assert manifest["pdf_preflight"]["passed"] is True
    assert len(manifest["files"]) == 6
