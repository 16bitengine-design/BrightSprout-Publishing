import json

from PIL import Image, ImageDraw

from brightsprout.quality import inspect_manifest, write_quality_report


def make_line_art(path):
    image = Image.new("RGB", (1748, 2480), "white")
    draw = ImageDraw.Draw(image)
    draw.ellipse((350, 450, 1350, 1450), outline="black", width=18)
    draw.line((500, 1500, 1200, 1900), fill="black", width=16)
    image.save(path)


def test_quality_report_accepts_print_resolution_open_line_art(tmp_path):
    make_line_art(tmp_path / "line.png")
    Image.new("RGB", (1748, 2480), "white").save(tmp_path / "colour.png")
    # Add chromatic artwork.
    with Image.open(tmp_path / "colour.png") as im:
        draw = ImageDraw.Draw(im)
        draw.rectangle((300, 300, 1400, 1800), fill=(30, 150, 80))
        im.save(tmp_path / "colour.png")
    pages = [{
        "page_id": "p1",
        "original_art": "line.png",
        "solution_art": "colour.png",
    }]
    manifest = {"book_id": "qa-test", "title": "QA test", "pages": pages}
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    report = inspect_manifest(path)
    assert report["passed"] is True
    assert report["pages_checked"] == 1
    assert report["artistic_quality_assessed"] is False


def test_quality_report_rejects_low_resolution_art(tmp_path):
    Image.new("RGB", (300, 300), "white").save(tmp_path / "line.png")
    Image.new("RGB", (300, 300), "red").save(tmp_path / "colour.png")
    manifest = {
        "book_id": "low-res",
        "title": "Low resolution",
        "pages": [{
            "page_id": "p1",
            "original_art": "line.png",
            "solution_art": "colour.png",
        }],
    }
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest))
    report = inspect_manifest(path)
    assert report["passed"] is False
    assert "p1" in report["failed_page_ids"]



def test_written_quality_report_is_valid_json(tmp_path):
    make_line_art(tmp_path / "line.png")
    with Image.open(tmp_path / "line.png") as im:
        draw = ImageDraw.Draw(im)
        draw.rectangle((300, 300, 1400, 1800), fill=(30, 150, 80))
        im.save(tmp_path / "colour.png")
    manifest = {
        "book_id": "json-report",
        "title": "JSON report",
        "pages": [{"page_id": "p1", "original_art": "line.png", "solution_art": "colour.png"}],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    report_path = tmp_path / "report.json"
    report = write_quality_report(manifest_path, report_path)
    assert json.loads(report_path.read_text()) == report
