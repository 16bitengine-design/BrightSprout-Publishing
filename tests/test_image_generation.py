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
        assert image.info["dpi"] == (300.0, 300.0)
