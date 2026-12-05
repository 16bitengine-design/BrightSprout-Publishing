from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader

from brightsprout.colouring_pipeline import build_colouring_book, validate_colouring_package


def test_full_colouring_pipeline_builds_fal_paired_a5_pdfs_and_embeds_each_page_art(monkeypatch, tmp_path: Path):
    plan = {
        "schema_version": 1,
        "book_id": "garden-friends-colouring",
        "title": "Garden Friends",
        "category": "colouring",
        "age_range": {"min_age": 5, "max_age": 7},
        "trim_size": "A5",
        "minimum_pages": 36,
        "pages": [
            {
                "page_id": f"page-{index:03d}",
                "scene_description": f"A distinct garden scene {index} with children, plants and friendly animals.",
            }
            for index in range(1, 37)
        ],
    }
    plan_path = tmp_path / "colouring-plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")

    call_count = 0

    def fake_request(prompt, api_key, references=None):
        nonlocal call_count
        call_count += 1
        buffer = io.BytesIO()
        if "pure black ink line art" in prompt:
            image = Image.new("RGB", (600, 800), "white")
            draw = ImageDraw.Draw(image)
            offset = (call_count - 1) // 2
            draw.ellipse((100 + offset, 120, 500, 650), outline="black", width=8)
            draw.line((150, 600 - offset, 450, 600 - offset), fill="black", width=8)
        else:
            image = Image.new("RGB", (600, 800), (220, 150, 80 + call_count))
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setenv("FAL_KEY", "test-key")
    monkeypatch.setattr("brightsprout.image_generation._request_image", fake_request)
    package_dir = tmp_path / "colouring-package"
    archive = build_colouring_book(plan_path, package_dir)

    assert archive.is_file()
    report = validate_colouring_package(package_dir)
    assert report["passed"] is True
    assert report["commercially_ready"] is False
    assert report["pages"] == 36

    summary = json.loads((package_dir / "production-summary.json").read_text(encoding="utf-8"))
    assert summary["artwork_technical_preflight"] == "passed"
    assert summary["artistic_quality_assessed"] is False
    assert summary["commercially_ready"] is False
    assert summary["print_ready"] is False
    assert "fal.ai" in summary["artwork_method"]
    original = PdfReader(str(package_dir / summary["editions"]["original"]))
    solution = PdfReader(str(package_dir / summary["editions"]["solution"]))
    assert len(original.pages) == len(solution.pages) == 36
    assert all(len(page.images) == 1 for page in original.pages)
    assert all(len(page.images) == 1 for page in solution.pages)
    assert (package_dir / "cover-design-proof.pdf").is_file()
    assert (package_dir / "artwork" / "cover-artwork.png").is_file()
    assert (package_dir / "artwork" / "cover-artwork-manifest.json").is_file()
