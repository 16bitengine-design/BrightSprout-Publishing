from PIL import Image
import json

from brightsprout.procedural_art import ANIMALS, CANVAS, PageIllustrator, infer_page_characters, render_book_plan, render_illustration


def test_local_renderer_creates_matching_print_resolution_art(tmp_path):
    line = render_illustration(
        "A friendly rabbit plays beside a river in a forest",
        "page-001", "rabbit", tmp_path / "line.png", colour=False,
    )
    colour = render_illustration(
        "A friendly rabbit plays beside a river in a forest",
        "page-001", "rabbit", tmp_path / "colour.png", colour=True,
    )
    with Image.open(line) as original, Image.open(colour) as solution:
        assert original.size == CANVAS
        assert solution.size == CANVAS
        assert original.info["dpi"][0] >= 299
        assert solution.info["dpi"][0] >= 299
        assert len(original.getcolors(maxcolors=1000000)) < 256
        assert len(solution.getcolors(maxcolors=1000000)) > len(original.getcolors(maxcolors=1000000))


def test_local_renderer_is_deterministic(tmp_path):
    first = render_illustration("A lion visits a garden", "p1", "lion", tmp_path / "a.png", False)
    second = render_illustration("A lion visits a garden", "p1", "lion", tmp_path / "b.png", False)
    assert first.read_bytes() == second.read_bytes()



def test_render_book_plan_keeps_manifest_asset_paths_relative_to_manifest(tmp_path, monkeypatch):
    def fake_render(description, page_id, character, output, colour):
        output.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (200, 200), "white" if not colour else "green").save(output)
        return output

    monkeypatch.setattr("brightsprout.procedural_art.render_illustration", fake_render)
    plan = {
        "book_id": "path-check",
        "title": "Path Check",
        "category": "fairy_tale_folktale",
        "characters": [{"name": "Nala", "species": "elephant"}],
        "story_beats": [
            "beginning_and_setting",
            "introduction_of_main_characters",
            "important_events_and_decisions",
            "climax_or_turning_point",
            "resolution_and_ending",
        ],
        "pages": [
            {"page_id": f"p{index:02d}", "text": f"Story page {index}",
             "story_beat": "beginning_and_setting", "scene_description": f"Scene {index}"}
            for index in range(1, 37)
        ],
    }
    source = tmp_path / "plan.json"
    source.write_text(json.dumps(plan), encoding="utf-8")
    manifest_path = render_book_plan(source, "generated")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assert manifest["book_type"] == "fairy_tale_or_folktale"
    assert manifest["pages"][0]["story_text"] == "Story page 1"
    for page in manifest["pages"]:
        assert (tmp_path / page["original_art"]).is_file()
        assert (tmp_path / page["solution_art"]).is_file()



def test_story_illustrations_select_only_characters_mentioned_on_each_page(tmp_path):
    plan = {
        "characters": [
            {"name": "Nala", "species": "elephant"},
            {"name": "Tuli", "species": "tortoise"},
            {"name": "Kena", "species": "weaver bird"},
            {"name": "Biko", "species": "monkey"},
        ]
    }
    cast = infer_page_characters(plan, "Nala and Tuli meet Kena the weaver bird near the stream.")
    assert cast == ["elephant", "turtle", "bird"]

    image = render_illustration(
        "Nala and Tuli meet Kena the weaver bird near the stream.",
        "multi-cast-page", cast, tmp_path / "multi-cast.png", colour=True,
    )
    assert image.is_file()
    with Image.open(image) as rendered:
        assert rendered.size == CANVAS



def test_scene_action_is_passed_into_character_pose(tmp_path, monkeypatch):
    captured = []
    original = PageIllustrator.animal

    def track_action(self, kind, x, y, scale, seed, action="standing"):
        captured.append(action)
        return original(self, kind, x, y, scale, seed, action)

    monkeypatch.setattr(PageIllustrator, "animal", track_action)
    render_illustration("A friendly rabbit is waving beside a tree", "wave-page",
                        "rabbit", tmp_path / "wave.png", colour=True)
    assert captured == ["waving"]



def test_all_supported_animal_profiles_render_distinct_artwork(tmp_path):
    import hashlib

    digests = set()
    for species in ANIMALS:
        output = render_illustration(
            "A friendly character explores a woodland garden",
            f"species-{species}", species, tmp_path / f"{species}.png", colour=True,
        )
        with Image.open(output) as rendered:
            assert rendered.size == CANVAS
            assert rendered.getbbox() is not None
        digests.add(hashlib.sha256(output.read_bytes()).hexdigest())
    assert len(digests) == len(ANIMALS)


def test_storybook_renderer_refuses_geometric_placeholder_art(tmp_path):
    import pytest
    from brightsprout.procedural_art import render_storybook_artwork

    with pytest.raises(RuntimeError, match="does not meet BrightSprout's illustration standard"):
        render_storybook_artwork(tmp_path / "plan.json", tmp_path / "art", tmp_path / "output.json")
    assert not (tmp_path / "art").exists()
