import json
from pathlib import Path

import pytest

from brightsprout.cycle_manager import (
    CycleError, complete_book, fail_book, new_state, reserve_next_book, cycle_status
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
    with pytest.raises(CycleError, match="fairy_tales|field"):
        reserve_next_book(path, ideas, "2026-W49")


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
