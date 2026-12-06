from __future__ import annotations

from brightsprout.editorial_quality import inspect_editorial_quality


def test_editorial_preflight_blocks_empty_and_repeated_pages():
    plan = {
        "title": "A Book for Children",
        "age_range": {"min_age": 6, "max_age": 8},
        "category": "storybook",
        "pages": [
            {"text": "The children find a lost seed and decide to help it grow.", "story_beat": "opening"},
            {"text": "The children find a lost seed and decide to help it grow.", "story_beat": "opening"},
            {"text": "", "story_beat": "ending"},
        ],
    }
    report = inspect_editorial_quality(plan)
    assert report["passed"] is False
    assert any("repeated" in item for item in report["blockers"])
    assert any("without reader-facing text" in item for item in report["blockers"])
    assert report["human_review_required"] is True


def test_editorial_preflight_flags_obvious_unsafe_instructions():
    plan = {
        "title": "Stay Safe",
        "age_range": {"min_age": 6, "max_age": 8},
        "category": "life_skills",
        "pages": [{"instruction": "Play with matches beside the dry grass."} for _ in range(8)],
    }
    report = inspect_editorial_quality(plan)
    assert report["passed"] is False
    assert any("unsafe fire instruction" in item for item in report["blockers"])


def test_editorial_preflight_never_claims_human_signoff():
    plan = {
        "title": "A Small Book",
        "age_range": {"min_age": 6, "max_age": 8},
        "category": "storybook",
        "pages": [
            {"text": f"Page {number} introduces a different part of the adventure.", "story_beat": beat}
            for number, beat in enumerate(["opening", "character", "rising_action", "resolution"] * 2, 1)
        ],
    }
    report = inspect_editorial_quality(plan)
    assert report["human_review_required"] is True
    assert set(report["human_signoffs"].values()) == {"pending"}
