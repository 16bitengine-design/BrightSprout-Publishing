from __future__ import annotations

import json

import pytest
from PIL import Image

from brightsprout.image_generation import (
    EDIT_MODEL, MODEL, OUTPUT_SIZE, ImageGenerationError, _prepare_a5,
    estimate_cost_usd, generate_storybook_artwork, generate_page_artwork,
)


def _brief(path):
    path.write_text(json.dumps({
        "title": "River Friends",
        "character_reference_sheets": [{"character_id": "mina", "prompt": "curious rabbit"}],
        "pages": [{"page_id": "page-001", "page_number": 1, "scene_description": "Mina leaps across a stream."}],
    }), encoding="utf-8")


def test_missing_fal_key_fails_before_output_or_network(monkeypatch, tmp_path):
    brief = tmp_path / "brief.json"
    _brief(brief)
    monkeypatch.delenv("FAL_KEY", raising=False)
    with pytest.raises(ImageGenerationError, match="FAL_KEY"):
        generate_storybook_artwork(brief, tmp_path / "art")
    assert not (tmp_path / "art").exists()


def test_generation_stops_before_api_call_when_cost_cap_is_exceeded(tmp_path):
    brief = tmp_path / "brief.json"
    _brief(brief)
    with pytest.raises(ImageGenerationError, match="above the configured cap"):
        generate_storybook_artwork(
            brief, tmp_path / "art", api_key="test-key", max_estimated_cost_usd=0.001,
        )
    assert not (tmp_path / "art").exists()


def test_cost_estimate_accounts_for_reference_image_input():
    assert estimate_cost_usd(1, 1) > estimate_cost_usd(1, 0)
    assert estimate_cost_usd(1, 0) == pytest.approx(OUTPUT_SIZE[0] * OUTPUT_SIZE[1] / 1_000_000 * 0.005)


def test_prepare_a5_crops_and_exports_exact_300_dpi_dimensions(tmp_path):
    source, target = tmp_path / "source.png", tmp_path / "page-001.png"
    Image.new("RGB", (3072, 4096), "white").save(source)
    _prepare_a5(source, target)
    with Image.open(target) as image:
        assert image.size == (1748, 2480)
        assert all(abs(value - 300.0) < 0.01 for value in image.info["dpi"])


def test_generation_builds_character_references_before_page_art(monkeypatch, tmp_path):
    import io
    calls = []

    def fake_request(prompt, api_key, references=None):
        calls.append((prompt, list(references or [])))
        buffer = io.BytesIO()
        Image.new("RGB", (600, 800), (40 + len(calls), 120, 180)).save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setattr("brightsprout.image_generation._request_image", fake_request)
    brief = tmp_path / "brief.json"
    _brief(brief)
    manifest_path = generate_storybook_artwork(
        brief, tmp_path / "art", api_key="test-key", max_estimated_cost_usd=1.0,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(calls) == 2
    assert calls[0][1] == []
    assert len(calls[1][1]) == 1
    assert calls[1][1][0].name == "mina-reference.png"
    assert (tmp_path / "art" / "page-001.png").is_file()
    assert manifest["provider"] == "fal.ai"
    assert manifest["model"] == MODEL
    assert manifest["edit_model"] == EDIT_MODEL
    assert manifest["page_artwork_count"] == 1
    assert manifest["character_reference_count"] == 1


def test_generic_book_artwork_generates_one_unique_a5_image_per_required_page(monkeypatch, tmp_path):
    import io
    from brightsprout.generators.additional_books import create_life_skills_plan

    calls = []

    def fake_request(prompt, api_key, references=None):
        calls.append((prompt, list(references or [])))
        buffer = io.BytesIO()
        Image.new("RGB", (600, 800), (30 + len(calls), 130, 170)).save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setattr("brightsprout.image_generation._request_image", fake_request)
    plan_path = create_life_skills_plan(tmp_path / "life-skills.json")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    for page in plan["pages"]:
        page["illustration_required"] = True
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest_path = generate_page_artwork(
        plan_path, tmp_path / "life-skills-art", api_key="test-key",
        max_images=20, max_estimated_cost_usd=1.0,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(calls) == len(plan["pages"])
    assert manifest["page_artwork_count"] == len(plan["pages"])
    assert manifest["model"] == MODEL
    assert len(set(manifest["assets"])) == len(plan["pages"])
    for asset in manifest["assets"]:
        with Image.open(manifest_path.parent / asset) as image:
            assert image.size == (1748, 2480)
            assert image.info["dpi"] == pytest.approx((300, 300), abs=0.1)


def test_generic_book_artwork_cost_cap_blocks_before_fal_call(monkeypatch, tmp_path):
    from brightsprout.generators.additional_books import create_life_skills_plan

    def unexpected_request(*args, **kwargs):
        raise AssertionError("fal.ai must not be called when the cost cap is exceeded")

    monkeypatch.setattr("brightsprout.image_generation._request_image", unexpected_request)
    plan_path = create_life_skills_plan(tmp_path / "life-skills.json")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    for page in plan["pages"]:
        page["illustration_required"] = True
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    with pytest.raises(ImageGenerationError, match="above the configured cap"):
        generate_page_artwork(
            plan_path, tmp_path / "life-skills-art", api_key="test-key",
            max_estimated_cost_usd=0.001,
        )
    assert not (tmp_path / "life-skills-art").exists()


def test_colouring_generator_creates_paired_monochrome_and_matching_colour_art(monkeypatch, tmp_path):
    import io
    from brightsprout.image_generation import generate_colouring_artwork

    plan = {
        "schema_version": 1, "book_id": "colouring-test", "title": "Garden Friends",
        "category": "colouring", "age_range": {"min_age": 5, "max_age": 7},
        "trim_size": "A5", "pages": [
            {"page_id": f"page-{index:03d}", "scene_description": f"Garden activity scene {index}: a child explores plants and animals."}
            for index in range(1, 13)
        ],
    }
    plan_path = tmp_path / "colouring.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    calls = []

    def fake_request(prompt, api_key, references=None):
        calls.append((prompt, list(references or [])))
        buffer = io.BytesIO()
        if "pure black ink line art" in prompt:
            image = Image.new("RGB", (600, 800), "white")
            from PIL import ImageDraw
            draw = ImageDraw.Draw(image)
            draw.ellipse((150, 180, 450, 520), outline="black", width=8)
            draw.line((180, 500, 420, 500), fill="black", width=8)
        else:
            image = Image.new("RGB", (600, 800), (220, 150, 80))
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setattr("brightsprout.image_generation._request_image", fake_request)
    manifest_path = generate_colouring_artwork(
        plan_path, tmp_path / "art", api_key="test-key", max_estimated_cost_usd=2.0,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(calls) == 24  # one line-art image and one matching colour reference per page
    assert len(manifest["assets"]) == 12
    for asset in manifest["assets"]:
        assert (manifest_path.parent / asset["line_art"]).is_file()
        assert (manifest_path.parent / asset["colour_reference"]).is_file()
    assert calls[1][1] and calls[1][1][0].name == "page-001-line.png"
    assert manifest["artwork_status"] == "technical_checks_passed_pending_visual_editorial_review"


def test_colouring_generator_rejects_shaded_line_art(monkeypatch, tmp_path):
    import io
    from brightsprout.image_generation import generate_colouring_artwork, ImageGenerationError

    plan = {
        "schema_version": 1, "book_id": "colouring-shaded", "title": "Garden Friends",
        "category": "colouring", "age_range": {"min_age": 5, "max_age": 7},
        "trim_size": "A5", "pages": [
            {"page_id": f"page-{index:03d}", "scene_description": f"Garden activity scene {index}: a rabbit explores flowers."}
            for index in range(1, 13)
        ],
    }
    plan_path = tmp_path / "colouring.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")

    def shaded_request(prompt, api_key, references=None):
        buffer = io.BytesIO()
        Image.new("RGB", (600, 800), (150, 150, 150)).save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setattr("brightsprout.image_generation._request_image", shaded_request)
    with pytest.raises(ImageGenerationError, match="failed clean-page checks"):
        generate_colouring_artwork(plan_path, tmp_path / "art", api_key="test-key")



def test_comic_artwork_generates_one_landscape_asset_per_panel(monkeypatch, tmp_path):
    import io
    from brightsprout.generators.specialty_books import create_comic_plan

    calls = []

    def fake_request(prompt, api_key, references=None, image_size=None):
        calls.append((prompt, image_size))
        buffer = io.BytesIO()
        Image.new("RGB", (1600, 900), (30 + len(calls), 120, 170)).save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setattr("brightsprout.image_generation._request_image", fake_request)
    plan_path = create_comic_plan(tmp_path / "comic.json", pages=8)
    manifest_path = generate_page_artwork(
        plan_path, tmp_path / "comic-art", api_key="test-key",
        max_images=24, max_estimated_cost_usd=2.0,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(calls) == 24
    assert all(size == (2048, 1152) for _, size in calls)
    assert manifest["panel_artwork_count"] == 24
    assert len(manifest["assets"]) == 24
    assert len({asset["asset"] for asset in manifest["assets"]}) == 24
    for asset in manifest["assets"]:
        with Image.open(manifest_path.parent / asset["asset"]) as image:
            assert image.size == (2480, 1395)
            assert image.info["dpi"] == pytest.approx((300, 300), abs=0.1)
