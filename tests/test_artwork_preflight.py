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


def test_comic_artwork_preflight_requires_every_panel_illustration(tmp_path):
    import json

    from brightsprout.generators.specialty_books import create_comic_plan

    plan_path = create_comic_plan(
        tmp_path / "comic.json",
        title="Brightpath Crew",
        age_band="6-8",
        pages=8,
        variation_seed=0,
    )
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    report = inspect_plan_artwork(data, tmp_path)
    assert report["passed"] is False
    assert report["required_pages"] == 24
    assert len(report["blockers"]) == 24
    assert all("panel_id" in item for item in report["pages"])


def test_comic_artwork_preflight_passes_distinct_valid_panel_assets(tmp_path):
    import json

    from PIL import Image
    from brightsprout.generators.specialty_books import create_comic_plan

    plan_path = create_comic_plan(
        tmp_path / "comic.json",
        title="Brightpath Crew",
        age_band="6-8",
        pages=8,
        variation_seed=1,
    )
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    for page_index, page in enumerate(data["pages"]):
        for panel_index, panel in enumerate(page["panels"]):
            asset = f"art-{page_index}-{panel_index}.png"
            Image.new(
                "RGB", (2480, 1395),
                (page_index * 20, panel_index * 50, 100),
            ).save(tmp_path / asset)
            panel["illustration_path"] = asset

    report = inspect_plan_artwork(data, tmp_path)
    assert report["passed"] is True
    assert report["required_pages"] == 24
    assert report["pages_passed"] == 24
    assert not report["blockers"]



def test_artwork_preflight_blocks_symlink_that_escapes_book_directory(tmp_path):
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    Image.new("RGB", (1200, 1600), "white").save(outside_dir / "external.png")
    book_dir = tmp_path / "book"
    book_dir.mkdir()
    (book_dir / "linked-art").symlink_to(outside_dir, target_is_directory=True)

    plan = {
        "category": "picture_book",
        "pages": [
            {"page_id": "p1", "illustration_path": "linked-art/external.png"},
        ],
    }
    report = inspect_plan_artwork(plan, book_dir)
    assert report["passed"] is False
    assert report["pages"][0]["status"] == "blocked"
    assert "outside" in report["pages"][0]["issue"]
    assert any("unsafe" in blocker for blocker in report["blockers"])
