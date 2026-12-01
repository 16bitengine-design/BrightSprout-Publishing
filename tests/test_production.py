import pytest
from PIL import Image
from brightsprout.production import ProductionError, REQUIRED_STORY_BEATS, validate_manifest

def sample(tmp_path, kind="standard_coloring_or_activity"):
    Image.new("RGB", (100, 100), "white").save(tmp_path / "original.png")
    Image.new("RGB", (100, 100), "red").save(tmp_path / "solution.png")
    return {"schema_version": 1, "book_id": "sample", "title": "Sample", "book_type": kind,
            "story_beats": list(REQUIRED_STORY_BEATS),
            "pricing_ugx": {"original": 9000, "solution": 11000},
            "pages": [{"page_id": f"p{i}", "original_art": "original.png", "solution_art": "solution.png"} for i in range(36)]}

def test_accepts_36_page_pair(tmp_path):
    validate_manifest(sample(tmp_path), tmp_path)

def test_rejects_short_book(tmp_path):
    data = sample(tmp_path); data["pages"].pop()
    with pytest.raises(ProductionError, match="at least 36"):
        validate_manifest(data, tmp_path)

def test_story_requires_all_story_beats(tmp_path):
    data = sample(tmp_path, "fairy_tale_or_folktale"); data["story_beats"] = []
    with pytest.raises(ProductionError, match="Story is incomplete"):
        validate_manifest(data, tmp_path)

def test_story_requires_premium_prices(tmp_path):
    data = sample(tmp_path, "fairy_tale_or_folktale"); data["pricing_ugx"]["original"] = 8000
    with pytest.raises(ProductionError, match="Premium original price"):
        validate_manifest(data, tmp_path)
