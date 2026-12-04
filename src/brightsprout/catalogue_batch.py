"""Hands-off catalogue batch production from built-in BrightSprout recipes.

The batch factory creates one structured review draft for every currently
implemented book family. It needs no manually supplied title or topic. Drafts
remain blocked from commercial release until their editorial, artwork and
print gates are completed.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

from brightsprout.generators.additional_books import (
    create_activity_book_plan,
    create_beginner_reader_plan,
    create_chapter_book_plan,
    create_fairy_tale_plan,
    create_life_skills_plan,
    create_picture_book_plan,
    create_poetry_book_plan,
    create_reading_comprehension_plan,
)
from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.specialty_books import (
    create_comic_plan,
    create_early_learning_plan,
    create_reference_book_plan,
    create_stem_plan,
)
from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.review_package import build_review_package, validate_review_package
from brightsprout.procedural_art import render_storybook_artwork


class CatalogueBatchError(ValueError):
    """Raised when automated catalogue production or validation fails."""


def _recipes(plans_dir: Path) -> list[dict[str, Any]]:
    """Return stable, age-banded seed recipes for all currently supported families."""
    return [
        {
            "category": "picture_book", "title": "A Feather for Mina",
            "create": lambda path: create_picture_book_plan(
                path, "A Feather for Mina", "Mina", "Toto", "a woodland garden", "3-5", 12
            ),
        },
        {
            "category": "picture_book", "title": "My First Little Nature Book",
            "create": lambda path: create_picture_book_plan(
                path, "My First Little Nature Book", "Mina", "Toto", "a sunny garden", "0-2", 12
            ),
        },
        {
            "category": "storybook", "title": "The Woodland Friends",
            "create": lambda path: create_storybook_plan(
                path, "The Woodland Friends", "Mina", "Toto", "a woodland garden", "6-8", 18
            ),
        },
        {
            "category": "fairy_tale_folktale", "title": "The Little River's Big Journey",
            "create": lambda path: create_fairy_tale_plan(
                path, "The Little River's Big Journey", "elephant", "African woodland", "5-7", 36
            ),
        },
        {
            "category": "early_learning", "title": "Little Learners: Letters and Numbers",
            "create": lambda path: create_early_learning_plan(path, "Little Learners: Letters and Numbers", "3-5", 8),
        },
        {
            "category": "educational", "title": "Maths Skills Builder",
            "create": lambda path: create_math_workbook_plan(path, "Maths Skills Builder", "6-8", 8),
        },
        {
            "category": "educational", "title": "Read, Think and Understand",
            "create": lambda path: create_reading_comprehension_plan(path, "Read, Think and Understand", "6-8", 8),
        },
        {
            "category": "puzzle", "title": "Brain Games for Bright Minds",
            "create": lambda path: create_puzzle_book_plan(path, "Brain Games for Bright Minds", "6-8", 12),
        },
        {
            "category": "activity", "title": "Think, Choose and Explore",
            "create": lambda path: create_activity_book_plan(path, "Think, Choose and Explore", "6-8", 12),
        },
        {
            "category": "beginner_reader", "title": "Mina and the Red Kite",
            "create": lambda path: create_beginner_reader_plan(path, "Mina and the Red Kite", "6-8", 8),
        },
        {
            "category": "chapter_book", "title": "The Map of Whispering Hill",
            "create": lambda path: create_chapter_book_plan(path, "The Map of Whispering Hill", "9-10", 24),
        },
        {
            "category": "poetry_rhymes", "title": "Little Poems for Bright Days",
            "create": lambda path: create_poetry_book_plan(path, "Little Poems for Bright Days", "6-8", 12),
        },
        {
            "category": "life_skills", "title": "Everyday Choices: Life Skills for Kids",
            "create": lambda path: create_life_skills_plan(path, "Everyday Choices: Life Skills for Kids", "6-8", 8),
        },
        {
            "category": "knowledge_reference", "title": "Discover Our World",
            "create": lambda path: create_reference_book_plan(path, "Discover Our World", "6-8", 12),
        },
        {
            "category": "stem_exploration", "title": "Curious Minds: Safe STEM Explorations",
            "create": lambda path: create_stem_plan(path, "Curious Minds: Safe STEM Explorations", "6-8", 8),
        },
        {
            "category": "comic", "title": "Maya and Kito: The Garden Mystery",
            "create": lambda path: create_comic_plan(path, "Maya and Kito: The Garden Mystery", "6-8", 8),
        },
    ]


def produce_catalogue_batch(output_dir: str | Path) -> Path:
    """Generate a review package for every implemented book family without user topics."""
    destination = Path(output_dir).resolve()
    if destination.exists() and any(destination.iterdir()):
        raise CatalogueBatchError("Output directory must be empty; choose a fresh batch directory")
    destination.mkdir(parents=True, exist_ok=True)
    plans_dir = destination / "plans"
    packages_dir = destination / "review-packages"
    plans_dir.mkdir()
    packages_dir.mkdir()

    records = []
    for index, recipe in enumerate(_recipes(plans_dir), start=1):
        safe_id = recipe["title"].lower().replace(" ", "-").replace(":", "").replace("'", "")
        plan_path = plans_dir / f"{index:02d}-{safe_id}.json"
        recipe["create"](plan_path)
        if recipe["category"] in {"picture_book", "storybook", "fairy_tale_folktale", "beginner_reader"}:
            illustrated_plan = plans_dir / f"{plan_path.stem}-illustrated.json"
            artwork_dir = destination / "generated-art" / plan_path.stem
            render_storybook_artwork(plan_path, artwork_dir, illustrated_plan)
            plan_path = illustrated_plan
        package_dir = packages_dir / plan_path.stem
        archive = build_review_package(plan_path, package_dir)
        report = validate_review_package(package_dir)
        if not report.get("passed") or report.get("commercially_ready") is not False:
            raise CatalogueBatchError(f"Review package failed validation: {recipe['title']}")
        records.append({
            "book_id": report["book_id"],
            "title": report["title"],
            "category": recipe["category"],
            "page_count": len(json.loads(plan_path.read_text(encoding="utf-8"))["pages"]),
            "plan_path": plan_path.relative_to(destination).as_posix(),
            "package_directory": package_dir.relative_to(destination).as_posix(),
            "package_archive": archive.relative_to(destination).as_posix(),
            "status": "review_draft_not_print_ready",
            "commercially_ready": False,
        })

    index = {
        "schema_version": 1,
        "catalogue_name": "BrightSprout automated starter catalogue",
        "book_count": len(records),
        "books": records,
        "commercially_ready": False,
        "release_note": "Every item is a structured review draft. No item is approved for sale or printing.",
    }
    index_path = destination / "catalogue-batch.json"
    index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validate_catalogue_batch(destination)

    archive_path = destination.parent / f"{destination.name}-catalogue-batch.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(destination.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(destination).as_posix())
    return archive_path


def validate_catalogue_batch(output_dir: str | Path) -> dict[str, Any]:
    """Revalidate every included review package and the catalogue index."""
    root = Path(output_dir).resolve()
    try:
        index = json.loads((root / "catalogue-batch.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogueBatchError(f"Could not read catalogue batch index: {exc}") from exc
    if index.get("schema_version") != 1 or index.get("commercially_ready") is not False:
        raise CatalogueBatchError("Catalogue batch must remain a version-1 review draft")
    books = index.get("books")
    if not isinstance(books, list) or len(books) != index.get("book_count") or not books:
        raise CatalogueBatchError("Catalogue index has an invalid book count")
    seen_ids: set[str] = set()
    for book in books:
        if book.get("commercially_ready") is not False or book.get("status") != "review_draft_not_print_ready":
            raise CatalogueBatchError("A catalogue entry is incorrectly marked as release-ready")
        if book["book_id"] in seen_ids:
            raise CatalogueBatchError(f"Duplicate book_id in catalogue: {book['book_id']}")
        seen_ids.add(book["book_id"])
        package_dir = root / book["package_directory"]
        report = validate_review_package(package_dir)
        if report["book_id"] != book["book_id"]:
            raise CatalogueBatchError(f"Package identity mismatch for {book['title']}")
    return {
        "book_count": len(books),
        "unique_book_ids": len(seen_ids),
        "commercially_ready": False,
        "passed": True,
    }
