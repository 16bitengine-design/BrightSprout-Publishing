import json

import pytest

from brightsprout.character_bible import build_character_bible, character_prompt_block


def test_character_bible_is_stable_and_has_distinctive_design_details():
    characters = [
        {"name": "Nala", "species": "elephant", "role": "protagonist"},
        {"name": "Tuli", "species": "tortoise", "role": "supporting friend"},
    ]
    first = build_character_bible(characters)
    second = build_character_bible(characters)
    assert first == second
    assert first[0]["signature_features"] != first[1]["signature_features"]
    assert "same position" in " ".join(first[0]["continuity_rules"])
    prompt = character_prompt_block(first)
    assert "Nala (elephant)" in prompt
    assert "Tuli (tortoise)" in prompt


def test_character_bible_rejects_missing_and_duplicate_identity():
    with pytest.raises(ValueError, match="requires a name and species"):
        build_character_bible([{"name": "Nala"}])
    with pytest.raises(ValueError, match="duplicate character name"):
        build_character_bible([
            {"name": "Nala", "species": "elephant"},
            {"name": "nala", "species": "lion"},
        ])
