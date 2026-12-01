import json

import pytest

from brightsprout.fal_provider import (
    FalGenerationError,
    _find_image_url,
    _render_template,
    generate_book_art,
)


def test_finds_nested_fal_image_url():
    result = {"images": [{"content_type": "image/png", "url": "https://example.test/a.png"}]}
    assert _find_image_url(result) == "https://example.test/a.png"


def test_renders_nested_argument_template():
    template = {"prompt": "{prompt}", "image_url": "{reference_image_url}", "nested": ["{negative_prompt}"]}
    rendered = _render_template(template, {
        "prompt": "A friendly elephant",
        "reference_image_url": "https://example.test/ref.png",
        "negative_prompt": "blurry",
    })
    assert rendered["prompt"] == "A friendly elephant"
    assert rendered["image_url"] == "https://example.test/ref.png"
    assert rendered["nested"] == ["blurry"]


def test_requires_endpoint_and_key(tmp_path, monkeypatch):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"book_id": "test", "title": "Test", "pages": [{}] * 36}))
    monkeypatch.delenv("FAL_MODEL_ID", raising=False)
    monkeypatch.delenv("FAL_KEY", raising=False)
    with pytest.raises(FalGenerationError, match="FAL_MODEL_ID"):
        generate_book_art(plan, tmp_path / "out")


def test_rejects_line_template_without_reference_mapping(tmp_path, monkeypatch):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({"book_id": "test", "title": "Test", "pages": [{}] * 36}))
    monkeypatch.setenv("FAL_MODEL_ID", "example/model")
    monkeypatch.setenv("FAL_KEY", "test-key")
    monkeypatch.setenv("FAL_LINE_ARGUMENTS_JSON", '{"prompt":"{prompt}"}')
    with pytest.raises(FalGenerationError, match="reference_image_url"):
        generate_book_art(plan, tmp_path / "out")
