import json
from pathlib import Path

import pytest

from brightsprout.generators.puzzle_books import AGE_PROFILES
from brightsprout.idea_engine import (
    IDEA_TEMPLATES,
    IdeaEngineError,
    discover_book_ideas,
    produce_idea_batch,
    validate_book_ideas,
    _create_plan,
)


def test_idea_discovery_is_deterministic_and_ledger_prevents_repeats(tmp_path: Path):
    ledger = tmp_path / "production" / "idea-ledger.json"
    first_path = discover_book_ideas(5, 123, ledger, tmp_path / "first.json")
    second_path = discover_book_ideas(5, 123, ledger, tmp_path / "second.json")
    first = json.loads(first_path.read_text(encoding="utf-8"))
    second = json.loads(second_path.read_text(encoding="utf-8"))
    first_ids = {idea["idea_id"] for idea in first["ideas"]}
    second_ids = {idea["idea_id"] for idea in second["ideas"]}
    assert len(first_ids) == 5
    assert len(second_ids) == 5
    assert first_ids.isdisjoint(second_ids)
    assert len(json.loads(ledger.read_text(encoding="utf-8"))["issued_idea_ids"]) == 10


def test_idea_validation_rejects_duplicate_or_unknown_ids():
    payload = {"schema_version": 1, "ideas": [dict(IDEA_TEMPLATES[0]), dict(IDEA_TEMPLATES[0])]}
    with pytest.raises(IdeaEngineError, match="unique"):
        validate_book_ideas(payload)
    payload = {"schema_version": 1, "ideas": [{"idea_id": "not-a-real-idea"}]}
    with pytest.raises(IdeaEngineError, match="Unknown curated"):
        validate_book_ideas(payload)


def test_idea_batch_generates_review_packages_and_keeps_release_blocked(tmp_path: Path):
    puzzle_idea = next(idea for idea in IDEA_TEMPLATES if idea["generator"] == "puzzle")
    selected = [dict(IDEA_TEMPLATES[0]), dict(puzzle_idea)]
    ideas_path = tmp_path / "ideas.json"
    ideas_path.write_text(
        json.dumps({"schema_version": 1, "seed": 7, "idea_count": 2, "ideas": selected}),
        encoding="utf-8",
    )
    archive = produce_idea_batch(ideas_path, tmp_path / "idea-batch")
    assert archive.is_file()
    index = json.loads((tmp_path / "idea-batch" / "idea-batch.json").read_text(encoding="utf-8"))
    assert index["book_count"] == 2
    assert index["commercially_ready"] is False
    assert {book["category"] for book in index["books"]} == {"picture_book", "puzzle"}
    assert all(book["commercially_ready"] is False for book in index["books"])


def test_curated_puzzle_ideas_only_use_age_appropriate_supported_types():
    puzzle_ideas = [idea for idea in IDEA_TEMPLATES if idea["generator"] == "puzzle"]
    assert puzzle_ideas
    for idea in puzzle_ideas:
        allowed = set(AGE_PROFILES[idea["age_band"]]["puzzles"])
        assert set(idea["puzzle_types"]) <= allowed



def test_curated_colouring_ideas_create_real_colouring_category_plans_without_api_calls(tmp_path: Path):
    from brightsprout.book_types import validate_book_plan

    colouring_ideas = [idea for idea in IDEA_TEMPLATES if idea["generator"] == "colouring_book"]
    assert len(colouring_ideas) >= 2
    for idea in colouring_ideas:
        plan_path = _create_plan(dict(idea), tmp_path / f"{idea['idea_id']}.json")
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        validate_book_plan(plan)
        assert plan["category"] == "colouring"
        assert len(plan["pages"]) == idea["pages"] == 36
