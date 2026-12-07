from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader

from brightsprout.artwork_assets import ArtworkAssetError, attach_page_artwork
from brightsprout.book_types import BookPlanError
from brightsprout.generators.additional_books import (
    create_beginner_reader_plan, create_life_skills_plan, create_picture_book_plan,
)
from brightsprout.procedural_art import render_storybook_artwork
from brightsprout.review_package import build_review_package, validate_review_package


def make_artwork_set(plan_path: Path, artwork_dir: Path, *, low_resolution: bool = False,
                     duplicate_second: bool = False, omit_last: bool = False):
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    artwork_dir.mkdir(parents=True, exist_ok=True)
    width, height = (600, 800) if low_resolution else (1748, 2480)
    for index, page in enumerate(plan["pages"]):
        if omit_last and index == len(plan["pages"]) - 1:
            continue
        target = artwork_dir / f"{page['page_id']}.png"
        if duplicate_second and index == 1:
            shutil.copy2(artwork_dir / f"{plan['pages'][0]['page_id']}.png", target)
            continue
        image = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(image)
        colour = ((index * 17) % 255, (60 + index * 11) % 255, (120 + index * 7) % 255)
        draw.ellipse((120 + index * 4, 220, 650 + index * 4, 760), fill=colour)
        image.save(target, dpi=(300, 300))


def test_attached_artwork_is_embedded_and_preserved_in_review_package(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    artwork_dir = tmp_path / "artwork"
    make_artwork_set(plan_path, artwork_dir)
    attached_plan = attach_page_artwork(plan_path, artwork_dir, tmp_path / "picture-with-art.json")

    plan = json.loads(attached_plan.read_text(encoding="utf-8"))
    assert all(page.get("illustration_path") for page in plan["pages"])

    package_dir = tmp_path / "review-package"
    build_review_package(attached_plan, package_dir)
    report = validate_review_package(package_dir)
    assert report["passed"] is True
    manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
    assert manifest["illustration_pages_missing_assets"] == 0
    assert manifest["illustration_pages_with_assets"] == 12
    assert manifest["release_gates"]["illustration_quality"] == "not_verified"
    assert len(list((package_dir / "artwork_assets").glob("*.png"))) == 12

    packaged_plan = json.loads((package_dir / "source-plan.json").read_text(encoding="utf-8"))
    assert (package_dir / packaged_plan["pages"][0]["illustration_path"]).is_file()
    interior = next((package_dir / "interiors").glob("*-interior.pdf"))
    reader = PdfReader(str(interior))
    assert len(reader.pages[0].images) >= 1
    assert "A Feather for Mina" in (reader.pages[0].extract_text() or "")
    assert "A Feather for Mina" not in (reader.pages[1].extract_text() or "")


def test_artwork_attachment_rejects_low_resolution_images(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    artwork_dir = tmp_path / "low-res"
    make_artwork_set(plan_path, artwork_dir, low_resolution=True)
    with pytest.raises(ArtworkAssetError, match="requires at least"):
        attach_page_artwork(plan_path, artwork_dir, tmp_path / "low-res-plan.json")


def test_artwork_attachment_rejects_duplicate_and_missing_images(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    duplicate_dir = tmp_path / "duplicates"
    make_artwork_set(plan_path, duplicate_dir, duplicate_second=True)
    with pytest.raises(ArtworkAssetError, match="Duplicate artwork"):
        attach_page_artwork(plan_path, duplicate_dir, tmp_path / "duplicate-plan.json")

    missing_dir = tmp_path / "missing"
    make_artwork_set(plan_path, missing_dir, omit_last=True)
    with pytest.raises(ArtworkAssetError, match="Missing artwork"):
        attach_page_artwork(plan_path, missing_dir, tmp_path / "missing-plan.json")



def test_artwork_attachment_rejects_unsafe_page_ids(tmp_path: Path):
    plan_path = create_picture_book_plan(tmp_path / "picture.json", age_band="3-5", pages=12)
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["pages"][0]["page_id"] = "../outside"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    artwork_dir = tmp_path / "artwork"
    artwork_dir.mkdir()
    with pytest.raises(BookPlanError, match="safe filename components"):
        attach_page_artwork(plan_path, artwork_dir, tmp_path / "unsafe-plan.json")



def test_storybook_procedural_art_is_disabled_below_brightsprout_standard(tmp_path: Path):
    plan_path = create_beginner_reader_plan(tmp_path / "reader.json", pages=8)
    with pytest.raises(RuntimeError, match="does not meet BrightSprout's illustration standard"):
        render_storybook_artwork(
            plan_path, tmp_path / "storybook-art", tmp_path / "reader-with-art.json"
        )


def test_artwork_attachment_supports_non_story_categories_and_embeds_every_page(tmp_path: Path):
    plan_path = create_life_skills_plan(tmp_path / "life-skills.json")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    # The life-skills category profile itself requires page illustrations;
    # callers must not need to remember to set a per-page flag manually.

    artwork_dir = tmp_path / "life-skills-artwork"
    make_artwork_set(plan_path, artwork_dir)
    attached_plan = attach_page_artwork(
        plan_path, artwork_dir, tmp_path / "life-skills-with-art.json"
    )
    attached = json.loads(attached_plan.read_text(encoding="utf-8"))
    assert all(page.get("illustration_path") for page in attached["pages"])

    package_dir = tmp_path / "life-skills-with-art-package"
    build_review_package(attached_plan, package_dir)
    manifest = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
    assert manifest["illustration_pages_with_assets"] == len(attached["pages"])
    assert manifest["illustration_pages_with_embedded_images"] == len(attached["pages"])
    assert manifest["illustration_pages_missing_assets"] == 0

    interior = next((package_dir / "interiors").glob("*-interior.pdf"))
    reader = PdfReader(str(interior))
    assert len(reader.pages) == len(attached["pages"])
    assert all(page.images for page in reader.pages), (
        "Every required page illustration must be embedded in the actual PDF."
    )



def test_comic_artwork_attaches_one_landscape_image_to_every_panel(tmp_path: Path):
    from brightsprout.generators.specialty_books import create_comic_plan

    plan_path = create_comic_plan(tmp_path / "comic.json", pages=8)
    source_plan = json.loads(plan_path.read_text(encoding="utf-8"))
    artwork_dir = tmp_path / "comic-art"
    artwork_dir.mkdir()
    for page_index, page in enumerate(source_plan["pages"], start=1):
        for panel in page["panels"]:
            number = panel["panel_number"]
            image = Image.new(
                "RGB", (2480, 1395),
                ((page_index * 17 + number * 30) % 255, (page_index * 29 + 80) % 255, (page_index * 41 + 140) % 255),
            )
            draw = ImageDraw.Draw(image)
            draw.ellipse((300 + page_index * 7, 150, 900 + page_index * 7, 700), fill=(200, 120, (page_index * 13 + number * 30) % 255))
            draw.rectangle((1100, 200 + number * 20, 1500, 500 + page_index * 10), fill=(number * 50, page_index * 20 % 255, 90))
            image.save(artwork_dir / f"{page['page_id']}-panel-{number}.png", dpi=(300, 300))

    attached_path = attach_page_artwork(plan_path, artwork_dir, tmp_path / "comic-with-art.json")
    attached = json.loads(attached_path.read_text(encoding="utf-8"))
    assert all(
        panel.get("illustration_path")
        for page in attached["pages"]
        for panel in page["panels"]
    )
    assert all(not page.get("illustration_path") for page in attached["pages"])
    assert attached["artwork_provenance"]["asset_granularity"] == "one_illustration_per_panel"

    from brightsprout.layout_renderer import render_book_pdfs
    pdfs = render_book_pdfs(attached_path, tmp_path / "comic-pdfs", require_artwork=True)
    comic_pdf = PdfReader(str(pdfs[0]))
    assert len(comic_pdf.pages) == len(attached["pages"])
    assert all(len(page.images) >= 3 for page in comic_pdf.pages), (
        "Each comic page must embed a distinct illustration for all three panels."
    )
