from __future__ import annotations

import json
import zipfile
from pathlib import Path

from brightsprout.catalogue_batch import produce_catalogue_batch, validate_catalogue_batch


def test_catalogue_batch_generates_unique_review_packages_without_manual_topics(tmp_path: Path):
    destination = tmp_path / "starter-catalogue"
    archive = produce_catalogue_batch(destination)

    assert archive.is_file()
    report = validate_catalogue_batch(destination)
    assert report["passed"] is True
    assert report["book_count"] == 16
    assert report["unique_book_ids"] == 16
    assert report["commercially_ready"] is False

    index = json.loads((destination / "catalogue-batch.json").read_text(encoding="utf-8"))
    assert len(index["books"]) == 16
    assert all(book["commercially_ready"] is False for book in index["books"])
    assert {book["category"] for book in index["books"]} >= {
        "picture_book", "storybook", "fairy_tale_folktale", "educational",
        "puzzle", "activity", "beginner_reader", "chapter_book",
        "poetry_rhymes", "life_skills", "knowledge_reference",
        "stem_exploration", "comic",
    }
    with zipfile.ZipFile(archive) as bundle:
        assert "catalogue-batch.json" in bundle.namelist()
