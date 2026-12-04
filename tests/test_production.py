from PIL import Image
import pytest

from brightsprout.production import ProductionError, REQUIRED_STORY_BEATS, validate_manifest


def sample(tmp_path, kind="standard_coloring_or_activity"):
    Image.new("RGB", (120, 120), "white").save(tmp_path / "original.png")
    Image.new("RGB", (120, 120), "red").save(tmp_path / "solution.png")
    beats = sorted(REQUIRED_STORY_BEATS)
    pages = []
    for i in range(36):
        pages.append({
            "page_id": f"p{i}",
            "scene_description": f"Scene illustration {i}",
            "story_beat": beats[i % len(beats)] if kind == "fairy_tale_or_folktale" else None,
            "original_art": "original.png" if i == 0 else f"original-{i}.png",
            "solution_art": "solution.png" if i == 0 else f"solution-{i}.png",
        })
        if i:
            shade = 255 - i
            Image.new("RGB", (120, 120), (shade, shade, shade)).save(tmp_path / f"original-{i}.png")
            Image.new("RGB", (120, 120), (255, max(0, 100-i), 0)).save(tmp_path / f"solution-{i}.png")
    return {
        "schema_version": 1, "book_id": "sample", "title": "Sample",
        "book_type": kind, "story_beats": beats,
        "pricing_ugx": {"original": 9000, "solution": 11000}, "pages": pages,
    }


def test_accepts_36_page_pair(tmp_path):
    validate_manifest(sample(tmp_path), tmp_path)


def test_rejects_short_book(tmp_path):
    data = sample(tmp_path)
    data["pages"].pop()
    with pytest.raises(ProductionError, match="at least 36"):
        validate_manifest(data, tmp_path)


def test_story_requires_all_story_beats_and_page_coverage(tmp_path):
    data = sample(tmp_path, "fairy_tale_or_folktale")
    for page in data["pages"]:
        if page["story_beat"] == "climax_or_turning_point":
            page["story_beat"] = "important_events_and_decisions"
    with pytest.raises(ProductionError, match="No illustrated pages cover"):
        validate_manifest(data, tmp_path)


def test_story_requires_premium_prices(tmp_path):
    data = sample(tmp_path, "fairy_tale_or_folktale")
    data["pricing_ugx"]["original"] = 8000
    with pytest.raises(ProductionError, match="Premium original price"):
        validate_manifest(data, tmp_path)


def test_original_art_must_be_monochrome(tmp_path):
    data = sample(tmp_path)
    Image.new("RGB", (120, 120), "blue").save(tmp_path / "bad.png")
    data["pages"][0]["original_art"] = "bad.png"
    with pytest.raises(ProductionError, match="must be monochrome"):
        validate_manifest(data, tmp_path)


def test_each_page_requires_scene_description(tmp_path):
    data = sample(tmp_path)
    data["pages"][0]["scene_description"] = ""
    with pytest.raises(ProductionError, match="scene_description"):
        validate_manifest(data, tmp_path)



def test_colour_detection_handles_balanced_channel_averages(tmp_path):
    # Red and cyan pixels balance their channel averages, but this is still colour art.
    image = Image.new("RGB", (120, 120), "red")
    for x in range(60, 120):
        for y in range(120):
            image.putpixel((x, y), (0, 255, 255))
    image.save(tmp_path / "balanced.png")
    data = sample(tmp_path)
    data["pages"][0]["solution_art"] = "balanced.png"
    validate_manifest(data, tmp_path)



def test_story_requires_every_declared_character_to_appear_in_artwork(tmp_path):
    data = sample(tmp_path, "fairy_tale_or_folktale")
    data["character_coverage"] = {
        "declared_species": ["elephant", "tortoise"],
        "illustrated_species": ["elephant"],
        "missing_species": ["tortoise"],
    }
    with pytest.raises(ProductionError, match="Story characters missing from all illustrations"):
        validate_manifest(data, tmp_path)
