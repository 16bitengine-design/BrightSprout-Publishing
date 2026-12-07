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


def test_math_editorial_preflight_checks_computed_answers_against_companion():
    plan = {
        "title": "Mango Maths",
        "age_range": {"min_age": 6, "max_age": 8},
        "category": "educational",
        "subject": "mathematics",
        "pages": [
            {"instruction": "Solve the sums.", "questions": [
                {"question_id": "q1", "prompt": "7 + 5 = ____"},
                {"question_id": "q2", "prompt": "14 − 6 = ____"},
            ]}
        ] + [{"text": f"Practice page {i}"} for i in range(7)],
        "companion_edition": {"type": "solutions", "pages": [
            {"answers": [
                {"question_id": "q1", "answer": 12},
                {"question_id": "q2", "answer": 9},
            ]}
        ]},
    }
    report = inspect_editorial_quality(plan)
    assert report["assessment_integrity"]["checked"] is True
    assert report["assessment_integrity"]["passed"] is False
    assert any("answer key mismatch" in item for item in report["assessment_integrity"]["issues"])


def test_puzzle_editorial_preflight_detects_wrong_pattern_answer():
    plan = {
        "title": "Pattern Puzzles",
        "age_range": {"min_age": 3, "max_age": 5},
        "category": "puzzle",
        "pages": [
            {"instruction": "Choose what comes next.", "puzzles": [
                {"puzzle_id": "p1", "type": "shape_pattern", "prompt": "● ▲ ● ▲ ● ?", "answer": "●"}
            ]}
        ] + [{"instruction": f"Solve puzzle page {i}."} for i in range(11)],
        "companion_edition": {"type": "answer_key", "pages": [
            {"answers": [{"puzzle_id": "p1", "answer": "●", "explanation": "The pattern alternates."}]}
        ]},
    }
    report = inspect_editorial_quality(plan)
    assert report["assessment_integrity"]["checked"] is True
    assert report["assessment_integrity"]["passed"] is False
    assert any("incorrect answer" in item for item in report["assessment_integrity"]["issues"])


def _comic_plan_for_editorial_test():
    return {
        "title": "The Brightpath Crew",
        "category": "comic",
        "age_range": {"min_age": 9, "max_age": 10},
        "series": {"team_name": "The Brightpath Crew"},
        "hero_profiles": [{"name": "Amani"}, {"name": "Nia"}],
        "pages": [
            {
                "heading": f"Scene {number}",
                "learning_takeaway": f"Lesson {number}: gather evidence before acting.",
                "panels": [
                    {"panel_number": 1, "visual": "Amani studies the map.", "character": "Amani",
                     "dialogue": "Let's check the route.", "acting": "She points to the map."},
                    {"panel_number": 2, "visual": "Nia checks the garden.", "character": "Nia",
                     "dialogue": "The soil is still wet.", "acting": "She kneels and observes."},
                    {"panel_number": 3, "visual": "The team compares notes.", "character": "Brightpath Crew",
                     "dialogue": "Clues first, teamwork always.", "acting": "They exchange notes while moving."},
                ],
            }
            for number in range(1, 9)
        ],
    }


def test_comic_editorial_preflight_reads_panel_content_and_accepts_valid_panels():
    from brightsprout.editorial_quality import _page_text

    plan = _comic_plan_for_editorial_test()
    assert "Let's check the route." in _page_text(plan["pages"][0])
    report = inspect_editorial_quality(plan)
    assert not any("Comic page" in item for item in report["blockers"])


def test_comic_editorial_preflight_accepts_the_generator_group_label():
    plan = _comic_plan_for_editorial_test()
    plan["pages"][0]["panels"][2]["character"] = "All four"
    report = inspect_editorial_quality(plan)
    assert not any("unknown character reference" in item for item in report["blockers"])


def test_comic_editorial_preflight_blocks_missing_panel_dialogue_and_static_acting():
    plan = _comic_plan_for_editorial_test()
    plan["pages"][0]["panels"][1]["dialogue"] = ""
    plan["pages"][0]["panels"][2]["acting"] = ""
    report = inspect_editorial_quality(plan)
    assert any("missing dialogue" in item for item in report["blockers"])
    assert any("missing acting" in item for item in report["blockers"])


def test_comic_editorial_preflight_blocks_bad_panel_order_and_unknown_hero():
    plan = _comic_plan_for_editorial_test()
    plan["pages"][0]["panels"][1]["panel_number"] = 3
    plan["pages"][0]["panels"][0]["character"] = "Unlisted Hero"
    report = inspect_editorial_quality(plan)
    assert any("sequential" in item for item in report["blockers"])
    assert any("unknown character reference" in item for item in report["blockers"])


def test_comic_editorial_preflight_blocks_missing_takeaway_and_short_panel_sequences():
    plan = _comic_plan_for_editorial_test()
    plan["pages"][0]["learning_takeaway"] = ""
    plan["pages"][1]["panels"] = plan["pages"][1]["panels"][:2]
    report = inspect_editorial_quality(plan)
    assert any("learning takeaway is missing" in item for item in report["blockers"])
    assert any("at least three structured panels" in item for item in report["blockers"])

def test_comic_editorial_preflight_blocks_overlong_speech_for_ages_six_to_eight():
    plan = _comic_plan_for_editorial_test()
    plan["age_range"] = {"min_age": 6, "max_age": 8}
    plan["pages"][0]["panels"][0]["dialogue"] = (
        "We should carefully investigate every possible route before we decide "
        "which safe action we need to take together."
    )
    report = inspect_editorial_quality(plan)
    assert any("14-word speech-balloon guide" in item for item in report["blockers"])


def test_comic_editorial_preflight_allows_longer_speech_for_older_readers():
    plan = _comic_plan_for_editorial_test()
    plan["age_range"] = {"min_age": 9, "max_age": 10}
    plan["pages"][0]["panels"][0]["dialogue"] = (
        "We should carefully investigate every possible route before we decide "
        "which safe action we need to take together."
    )
    report = inspect_editorial_quality(plan)
    assert not any("speech-balloon guide" in item for item in report["blockers"])

