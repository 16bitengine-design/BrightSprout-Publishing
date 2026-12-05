from __future__ import annotations

import json
from pathlib import Path

import pytest
from pypdf import PdfReader
from PIL import Image

from brightsprout.full_wrap_cover import CoverSpecError, render_full_wrap_cover, validate_printer_cover_spec
from brightsprout.generators.additional_books import create_picture_book_plan


def sample_spec():
    return {
        "printer_name": "Test printer profile",
        "binding": "perfect_bound",
        "trim_width_mm": 148,
        "trim_height_mm": 210,
        "bleed_mm": 3,
        "spine_width_mm": 4.5,
        "safe_margin_mm": 5,
        "back_cover_copy": "A friendly story for young readers.",
    }


def test_full_wrap_cover_uses_explicit_printer_dimensions(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    Image.new("RGB", (1200, 1700), "white").save(tmp_path / "cover.png")
    plan["cover_artwork_path"] = "cover.png"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    spec_path = tmp_path / "printer.json"
    spec_path.write_text(json.dumps(sample_spec()), encoding="utf-8")
    output = render_full_wrap_cover(plan_path, spec_path, tmp_path / "full-wrap.pdf")

    reader = PdfReader(str(output))
    page = reader.pages[0]
    expected_width = (2 * 148 + 4.5 + 2 * 3) * 72 / 25.4
    expected_height = (210 + 2 * 3) * 72 / 25.4
    assert abs(float(page.mediabox.width) - expected_width) < 0.5
    assert abs(float(page.mediabox.height) - expected_height) < 0.5
    text = page.extract_text() or ""
    assert "FINAL COVER ARTWORK REQUIRED" not in text
    assert "FULL-WRAP LAYOUT PROOF" in text
    assert len(page.images) >= 1
    assert "BARCODE RESERVE" in text
    assert "BrightSprout Publishing" in text

    used_fonts = []
    def collect_fonts(value, _cm, _tm, font_dict, _font_size):
        if value and value.strip() and font_dict:
            used_fonts.append(str(font_dict.get("/BaseFont", "")))
    page.extract_text(visitor_text=collect_fonts)
    assert used_fonts and all("Helvetica" not in name for name in used_fonts)


def test_printer_spec_rejects_trim_mismatch_and_missing_identity(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    import json
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    wrong = sample_spec()
    wrong["trim_width_mm"] = 210
    with pytest.raises(CoverSpecError, match="does not match book trim"):
        validate_printer_cover_spec(plan, wrong)

    missing = sample_spec()
    missing.pop("printer_name")
    with pytest.raises(CoverSpecError, match="printer_name is required"):
        validate_printer_cover_spec(plan, missing)


def test_full_wrap_rejects_missing_cover_artwork(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    spec_path = tmp_path / "printer.json"
    spec_path.write_text(json.dumps(sample_spec()), encoding="utf-8")
    with pytest.raises(CoverSpecError, match="cover_artwork_path is required"):
        render_full_wrap_cover(plan_path, spec_path, tmp_path / "full-wrap.pdf")
