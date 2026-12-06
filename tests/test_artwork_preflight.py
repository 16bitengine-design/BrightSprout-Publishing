from __future__ import annotations

from PIL import Image

from brightsprout.artwork_preflight import inspect_plan_artwork


def test_artwork_preflight_blocks_missing_required_page_images(tmp_path):
    plan = {
        "category": "picture_book",
        "pages": [
            {"page_id": "p1", "illustration_required": True, "scene_description": "A garden"},
            {"page_id": "p2", "illustration_required": True, "scene_description": "A river"},
        ],
    }
    report = inspect_plan_artwork(plan, tmp_path)
    assert report["passed"] is False
    assert report["required_pages"] == 2
    assert len(report["blockers"]) == 2
    assert report["human_visual_review_required"] is True


def test_artwork_preflight_detects_duplicate_assets_and_reports_resolution(tmp_path):
    Image.new("RGB", (1000, 1400), "white").save(tmp_path / "one.png")
    plan = {
        "category": "picture_book",
        "pages": [
            {"page_id": "p1", "illustration_path": "one.png"},
            {"page_id": "p2", "illustration_path": "one.png"},
        ],
    }
    report = inspect_plan_artwork(plan, tmp_path)
    assert report["passed"] is False
    assert any("duplicate" in issue for issue in report["blockers"])
    assert report["human_visual_review_required"] is True
