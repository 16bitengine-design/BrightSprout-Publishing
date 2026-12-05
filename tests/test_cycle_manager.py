import json
from pathlib import Path

import pytest

from brightsprout.cycle_manager import (
    CycleError, complete_book, fail_book, new_state, reserve_next_book, cycle_status, FIELDS
)
from brightsprout.idea_engine import IDEA_TEMPLATES


def save(path: Path, state=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state or new_state()), encoding="utf-8")


def test_one_field_turn_at_a_time_and_no_cycle_skip(tmp_path):
    path = tmp_path / "cycle.json"
    save(path)
    first = reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    assert first["field_id"] == "picture_books"
    with pytest.raises(CycleError, match="already in progress"):
        reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    fail_book(path, "illustration preflight failed")
    assert cycle_status(path)["pending_fields"][0] == "picture_books"
    retry = reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    assert retry["field_id"] == "picture_books"


def test_review_only_package_cannot_advance_cycle(tmp_path):
    path = tmp_path / "cycle.json"
    save(path)
    reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    with pytest.raises(CycleError, match="review-only draft"):
        complete_book(path, "build/review.zip",
                      {"passed": True, "all_required_outputs_passed": True,
                       "commercially_ready": False}, "2026-12-01", "2026-W49")
    assert cycle_status(path)["active_reservation"] is not None


def test_companion_is_one_book_and_weekly_limit_is_three(tmp_path):
    path = tmp_path / "cycle.json"
    state = new_state()
    state["completed_by_week"]["2026-W49"] = 3
    save(path, state)
    with pytest.raises(CycleError, match="Weekly completion target"):
        reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")


def test_missing_field_idea_blocks_instead_of_skipping(tmp_path):
    path = tmp_path / "cycle.json"
    save(path)
    ideas = [item for item in IDEA_TEMPLATES if item["generator"] == "picture_book"]
    reserve_next_book(path, ideas, "2026-W49")
    fail_book(path, "retry")
    with pytest.raises(CycleError, match="picture_books"):
        reserve_next_book(path, [], "2026-W49")


def test_next_cycle_only_after_every_field_is_completed(tmp_path):
    path = tmp_path / "cycle.json"
    state = new_state()
    current = state["cycles"][0]
    for record in current["fields"].values():
        record["status"] = "completed"
    state["active_reservation"] = None
    save(path, state)
    # The next cycle starts only after every field in the previous cycle is complete.
    reservation = reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    assert reservation["cycle"] == 2
    assert reservation["field_id"] == "picture_books"
    assert cycle_status(path)["cycle"] == 2



def test_every_registered_field_has_a_real_matching_idea():
    for field in FIELDS:
        matches = [
            idea for idea in IDEA_TEMPLATES
            if idea["category"] in field["categories"]
            and idea["generator"] in field["generators"]
        ]
        assert matches, f"No eligible idea/generator for {field['id']}"


def test_math_has_fresh_ideas_for_a_later_cycle():
    math_ideas = [
        idea for idea in IDEA_TEMPLATES
        if idea["category"] == "educational" and idea["generator"] == "math_workbook"
    ]
    assert len({idea["idea_id"] for idea in math_ideas}) >= 2


def test_colouring_field_reserves_a_36_page_colouring_plan(tmp_path, monkeypatch):
    import brightsprout.cycle_manager as manager

    state_path = tmp_path / "cycle.json"
    state = new_state()
    for field_id, record in state["cycles"][0]["fields"].items():
        record["status"] = "completed" if field_id != "colouring" else "pending"
    save(state_path, state)

    idea = next(item for item in IDEA_TEMPLATES if item["generator"] == "colouring_book")
    archive = tmp_path / "colouring-review.zip"

    def fake_build(plan_path, package_dir):
        package_dir.mkdir(parents=True, exist_ok=True)
        (package_dir / "production-summary.json").write_text(
            json.dumps({"commercially_ready": False, "release_blockers": ["art review pending"]}),
            encoding="utf-8",
        )
        archive.write_bytes(b"review")
        return archive

    monkeypatch.setattr(manager, "build_colouring_book", fake_build)
    monkeypatch.setattr(manager, "validate_colouring_package",
                        lambda package_dir: {"passed": True, "commercially_ready": False})
    result = manager.produce_reserved_book(
        state_path, [idea], tmp_path / "output", "2026-W49"
    )
    plan = json.loads(Path(result["plan_path"]).read_text(encoding="utf-8"))
    assert result["field_id"] == "colouring"
    assert len(plan["pages"]) >= 36
    assert result["commercially_ready"] is False
    assert cycle_status(state_path)["active_reservation"]["field_id"] == "colouring"



def test_completion_requires_real_pdf_files_checksums_and_matching_release_digest(tmp_path):
    import hashlib
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    from PIL import Image
    from pypdf import PdfReader

    path = tmp_path / "cycle.json"
    save(path)
    reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    package = tmp_path / "package"
    package.mkdir()
    pdf_path = package / "interior.pdf"
    pdf = canvas.Canvas(str(pdf_path), pagesize=(420, 595))
    pdf.drawString(40, 540, "Verified release interior")
    pdf.showPage()
    pdf.save()
    cover_image = package / "cover-art.png"
    Image.new("RGB", (500, 700), (30, 120, 160)).save(cover_image)
    cover_path = package / "full-wrap-cover.pdf"
    cover = canvas.Canvas(str(cover_path), pagesize=(840, 595))
    cover.drawImage(ImageReader(str(cover_image)), 0, 0, width=840, height=595)
    cover.showPage()
    cover.save()
    manifest_path = package / "package-manifest.json"
    manifest_path.write_text(json.dumps({
        "schema_version": 1,
        "category": "chapter_book",
        "interior_page_count": 1,
        "companion_page_count": 0,
        "commercially_ready": True,
        "release_gates": {
            "illustration_quality": "passed",
            "editorial_review": "passed",
            "full_wrap_cover": "passed",
        },
        "release_blockers": [],
        "files": [
            {
                "path": "interior.pdf",
                "sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
                "page_count": len(PdfReader(str(pdf_path)).pages),
            },
            {
                "path": "full-wrap-cover.pdf",
                "sha256": hashlib.sha256(cover_path.read_bytes()).hexdigest(),
                "page_count": len(PdfReader(str(cover_path)).pages),
            },
        ],
    }), encoding="utf-8")
    digest = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    report = {
        "passed": True,
        "all_required_outputs_passed": True,
        "commercially_ready": True,
        "manifest_sha256": "not-the-package-digest",
    }
    with pytest.raises(CycleError, match="does not match"):
        complete_book(path, str(package), report, "2026-12-01", "2026-W49")
    report["manifest_sha256"] = digest
    completed = complete_book(path, str(package), report, "2026-12-01", "2026-W49")
    assert completed["completed_book_count"] == 1
    assert cycle_status(path)["active_reservation"] is None


def test_completion_rejects_missing_package_files_even_with_matching_manifest_digest(tmp_path):
    import hashlib

    path = tmp_path / "cycle.json"
    save(path)
    reserve_next_book(path, list(IDEA_TEMPLATES), "2026-W49")
    package = tmp_path / "package"
    package.mkdir()
    manifest_path = package / "package-manifest.json"
    manifest_path.write_text(json.dumps({
        "schema_version": 1,
        "category": "chapter_book",
        "commercially_ready": True,
        "release_gates": {"editorial_review": "passed"},
        "release_blockers": [],
        "files": [{"path": "missing.pdf", "sha256": "0" * 64, "page_count": 1}],
    }), encoding="utf-8")
    report = {
        "passed": True, "all_required_outputs_passed": True,
        "commercially_ready": True,
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
    }
    with pytest.raises(CycleError, match="file is missing"):
        complete_book(path, str(package), report, "2026-12-01", "2026-W49")


def test_cycle_rejects_cosmetic_title_variants_of_used_book_concepts(tmp_path):
    from brightsprout.cycle_manager import _content_fingerprint

    path = tmp_path / "cycle.json"
    state = new_state()
    original = next(item for item in IDEA_TEMPLATES if item["generator"] == "picture_book")
    state["history"].append({
        "idea_id": original["idea_id"],
        "title": original["title"],
        "content_fingerprint": _content_fingerprint(original),
    })
    save(path, state)

    cosmetic_variant = dict(original)
    cosmetic_variant["idea_id"] = original["idea_id"] + "-new-edition"
    cosmetic_variant["title"] = original["title"] + " — A New Adventure"

    with pytest.raises(CycleError, match="no fresh eligible idea"):
        reserve_next_book(path, [cosmetic_variant], "2026-W49")


def test_production_idea_requires_a_real_concept_and_learning_objective(tmp_path):
    path = tmp_path / "cycle.json"
    save(path)
    incomplete = dict(next(item for item in IDEA_TEMPLATES if item["generator"] == "picture_book"))
    incomplete["concept"] = ""
    with pytest.raises(CycleError, match="substantive concept"):
        reserve_next_book(path, [incomplete], "2026-W49")



def test_generated_plan_fingerprint_uses_page_content_not_titles():
    from brightsprout.cycle_manager import _generated_plan_fingerprint

    first = {
        "category": "educational",
        "age_range": {"min_age": 6, "max_age": 8},
        "title": "Maths at the Market",
        "pages": [{"page_id": "page-001", "page_number": 1,
                   "questions": [{"prompt": "3 + 4 = ?", "answer": 7}]}],
    }
    renamed = {**first, "title": "A Different Title",
               "pages": [{"page_id": "page-099", "page_number": 99,
                          "questions": [{"prompt": "3 + 4 = ?", "answer": 7}]}]}
    changed_content = {**first,
                       "pages": [{"page_id": "page-001", "page_number": 1,
                                  "questions": [{"prompt": "8 + 5 = ?", "answer": 13}]}]}
    assert _generated_plan_fingerprint(first) == _generated_plan_fingerprint(renamed)
    assert _generated_plan_fingerprint(first) != _generated_plan_fingerprint(changed_content)
