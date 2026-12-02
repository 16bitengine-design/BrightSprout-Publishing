from __future__ import annotations

import json
import pytest

from brightsprout.generators.story_illustrations import create_story_illustration_plan
from brightsprout.generators.storybooks import create_storybook_plan


def test_story_illustration_package_has_page_prompts_and_reference_sheets(tmp_path):
    plan_path = create_storybook_plan(tmp_path / "story.json", "River Friends", "Mina", "Toto", "a river valley")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["characters"] = [
        {"name": "Mina", "species": "rabbit", "role": "protagonist", "personality": "curious"},
        {"name": "Toto", "species": "tortoise", "role": "friend", "personality": "thoughtful"},
    ]
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    target = create_story_illustration_plan(plan_path, tmp_path / "art-plan.json")
    result = json.loads(target.read_text(encoding="utf-8"))
    assert len(result["pages"]) == 18
    assert len(result["character_bible"]) == 2
    assert len(result["character_reference_sheets"]) == 2
    assert all("avoid static front-facing poses" in page["prompt"] for page in result["pages"])
    assert result["artwork_status"] == "prompt_package_only_not_rendered"


def test_story_illustration_package_rejects_missing_scene(tmp_path):
    plan_path = create_storybook_plan(tmp_path / "story.json", "River Friends", "Mina", "Toto", "a river valley")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["pages"][0]["scene_description"] = ""
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(ValueError, match="scene_description"):
        create_story_illustration_plan(plan_path, tmp_path / "art-plan.json")
