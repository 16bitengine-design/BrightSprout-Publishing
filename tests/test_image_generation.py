from __future__ import annotations

import json

import pytest
from PIL import Image

from brightsprout.image_generation import (
    ImageGenerationError,
    _prepare_a5,
    generate_storybook_artwork,
)


def test_generation_stops_before_api_call_when_cost_cap_is_exceeded(tmp_path):
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps({
        "title": "River Friends",
        "character_reference_sheets": [{"character_id": "mina", "prompt": "rabbit"}],
        "pages": [{"page_id": "page-001", "page_number": 1, "scene_description": "Mina runs."}],
    }), encoding="utf-8")
    with pytest.raises(ImageGenerationError, match="above the configured cap"):
        generate_storybook_artwork(
            brief, tmp_path / "art", api_key="test-key",
            image_size="4K", max_estimated_cost_usd=0.30,
        )
    assert not (tmp_path / "art").exists()


def test_prepare_a5_crops_and_exports_exact_300_dpi_dimensions(tmp_path):
    source = tmp_path / "source.png"
    target = tmp_path / "page-001.png"
    Image.new("RGB", (3072, 4096), "white").save(source)
    _prepare_a5(source, target)
    with Image.open(target) as image:
        assert image.size == (1748, 2480)
        assert all(abs(value - 300.0) < 0.01 for value in image.info["dpi"])


def test_generation_builds_character_references_before_page_art(monkeypatch, tmp_path):
    import io

    calls = []

    def fake_request(prompt, api_key, size, references=None):
        calls.append((prompt, size, list(references or [])))
        buffer = io.BytesIO()
        Image.new("RGB", (600, 800), (40 + len(calls), 120, 180)).save(buffer, format="PNG")
        return buffer.getvalue()

    monkeypatch.setattr("brightsprout.image_generation._request_image", fake_request)
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps({
        "title": "River Friends",
        "character_reference_sheets": [
            {"character_id": "mina", "prompt": "Mina the curious rabbit"},
        ],
        "pages": [{
            "page_id": "page-001",
            "page_number": 1,
            "scene_description": "Mina leaps across a stream.",
            "text_safe_area": "upper third",
            "prompt": "Rich woodland picture-book art",
        }],
    }), encoding="utf-8")

    manifest_path = generate_storybook_artwork(
        brief, tmp_path / "art", api_key="test-key",
        image_size="2K", max_estimated_cost_usd=1.0,
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(calls) == 2
    assert calls[0][2] == []
    assert len(calls[1][2]) == 1
    assert calls[1][2][0].name == "mina-reference.png"
    assert (tmp_path / "art" / "page-001.png").is_file()
    assert manifest["page_artwork_count"] == 1
    assert manifest["character_reference_count"] == 1
    assert manifest["estimated_cost_usd"] == 0.202
