from PIL import Image

from brightsprout.procedural_art import CANVAS, render_illustration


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
