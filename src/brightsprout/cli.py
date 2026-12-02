"""Command-line entry point for BrightSprout Publishing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from brightsprout.illustration_briefs import create_illustration_briefs
from brightsprout.fal_provider import FalGenerationError, generate_book_art
from brightsprout.production import ProductionError, build_pair, load_manifest
from brightsprout.procedural_art import render_book_plan
from brightsprout.story_planner import create_story_plan
from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.story_illustrations import create_story_illustration_plan
from brightsprout.quality import write_quality_report
from brightsprout.book_types import BookPlanError, load_and_validate_book_plan

ROOT = Path(__file__).resolve().parents[2]
SPEC_PATH = ROOT / "BOOK_SPECIFICATION.yaml"


def validate_spec() -> int:
    if not SPEC_PATH.exists():
        print(f"Missing specification: {SPEC_PATH}")
        return 1
    spec = yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))
    defaults = spec.get("defaults", {})
    trim = defaults.get("trim_size", {})
    categories = spec.get("catalogue", {}).get("book_categories", [])
    checks = {
        "A5 colouring/activity default": trim.get("width_mm") == 148 and trim.get("height_mm") == 210,
        "36-page colouring/activity default": defaults.get("interior_pages") == 36,
        "paired editions retained for colouring/activity products": defaults.get("pairing", {}).get("required") is True,
        "premium fairy-tale/folktale profile": spec.get("book_types", {}).get("fairy_tale_or_folktale", {}).get("premium_pricing_required") is True,
        "general audience ages 0–13": spec.get("catalogue", {}).get("audience_age_min") == 0 and spec.get("catalogue", {}).get("audience_age_max") == 13,
        "broad multi-genre catalogue": len(categories) >= 12,
        "page count is category-specific": spec.get("catalogue", {}).get("page_count_policy") == "category_specific_not_universal",
        "companion editions are optional by category": spec.get("catalogue", {}).get("companion_editions") == "optional_and_category_specific",
    }
    for name, passed in checks.items():
        print(f"[{'PASS' if passed else 'FAIL'}] {name}")
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        print("Specification validation failed: " + ", ".join(failed))
        return 1
    print("BrightSprout general-purpose publishing specification is valid.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="brightsprout")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate-spec")
    plan_check = sub.add_parser("validate-plan", help="Validate a general-purpose children's book plan")
    plan_check.add_argument("plan", type=Path)
    build = sub.add_parser("build-pair", help="Build matching A5 PDFs from a manifest")
    build.add_argument("manifest", type=Path)
    build.add_argument("--output", type=Path, default=Path("build"))
    check = sub.add_parser("validate-book", help="Validate manifest and artwork assets")
    check.add_argument("manifest", type=Path)
    quality = sub.add_parser("quality-report", help="Run objective technical artwork preflight checks")
    quality.add_argument("manifest", type=Path)
    quality.add_argument("--output", type=Path, default=Path("build/quality-report.json"))
    story = sub.add_parser("create-story-plan", help="Generate an original 36+ page story plan")
    story.add_argument("--title", default="The Little River's Big Journey")
    story.add_argument("--hero", default="elephant", choices=["elephant", "lion", "giraffe", "rabbit", "turtle", "monkey", "bird", "fox", "bear"])
    story.add_argument("--setting", default="African woodland")
    story.add_argument("--age-band", default="5-7", choices=["2-3", "3-5", "5-7", "7-9", "9-12"])
    story.add_argument("--pages", type=int, default=38)
    story.add_argument("--output", type=Path, default=Path("catalogue/the-little-rivers-big-journey.json"))
    storybook = sub.add_parser("create-storybook-plan", help="Create a general-purpose storybook plan for ages 0–13")
    storybook.add_argument("--title", required=True)
    storybook.add_argument("--hero", required=True)
    storybook.add_argument("--friend", required=True)
    storybook.add_argument("--setting", required=True)
    storybook.add_argument("--age-band", default="6-8", choices=["0-2", "3-5", "6-8", "9-10", "11-13"])
    storybook.add_argument("--pages", type=int, default=18)
    storybook.add_argument("--characters-json", type=Path, default=None, help="JSON file containing named characters with species and design details")
    storybook.add_argument("--output", type=Path, default=Path("catalogue/storybook-plan.json"))
    mathbook = sub.add_parser("create-math-workbook-plan", help="Create an age-banded maths workbook with a verified answer key")
    mathbook.add_argument("--title", default="Maths Skills Builder")
    mathbook.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    mathbook.add_argument("--pages", type=int, default=8)
    mathbook.add_argument("--operations", nargs="+", choices=["addition", "subtraction", "multiplication", "division"], default=None)
    mathbook.add_argument("--output", type=Path, default=Path("catalogue/maths-skills-builder.json"))
    puzzlebook = sub.add_parser("create-puzzle-book-plan", help="Create an age-banded puzzle book and matching answer key")
    puzzlebook.add_argument("--title", default="Brain Games for Bright Minds")
    puzzlebook.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    puzzlebook.add_argument("--pages", type=int, default=12)
    puzzlebook.add_argument("--puzzle-types", nargs="+", choices=["shape_pattern", "number_sequence", "odd_one_out", "simple_math", "logic_equation", "word_order"], default=None)
    puzzlebook.add_argument("--output", type=Path, default=Path("catalogue/brain-games.json"))
    story_art = sub.add_parser("create-story-illustration-plan", help="Create page prompts and character reference sheets for a storybook plan")
    story_art.add_argument("plan", type=Path)
    story_art.add_argument("--output", type=Path, default=Path("build/story-illustration-plan.json"))
    fal_art = sub.add_parser("generate-fal-art", help="Generate paired illustrations using a configured fal.ai model")
    fal_art.add_argument("plan", type=Path)
    fal_art.add_argument("--output", type=Path, default=Path("generated"))
    fal_art.add_argument("--model-id", default=None, help="Override FAL_MODEL_ID for this run")
    render = sub.add_parser("render-book-plan", help="Generate paired artwork locally from a page plan")
    render.add_argument("plan", type=Path)
    render.add_argument("--output", type=Path, default=Path("generated"))
    briefs = sub.add_parser("create-art-briefs", help="Create paired illustration prompts")
    briefs.add_argument("manifest", type=Path)
    briefs.add_argument("--output", type=Path, default=Path("build/illustration-briefs.json"))
    args = parser.parse_args()
    try:
        if args.command == "validate-spec":
            raise SystemExit(validate_spec())
        if args.command == "validate-plan":
            plan = load_and_validate_book_plan(args.plan)
            print(f"Book plan is valid: {plan['title']} ({plan['category']}, ages {plan['age_range']['min_age']}–{plan['age_range']['max_age']}, {len(plan['pages'])} pages)")
            return
        if args.command == "create-story-illustration-plan":
            target = create_story_illustration_plan(args.plan, args.output)
            print(f"Created story illustration prompt package (not rendered artwork): {target}")
            return
        if args.command == "create-puzzle-book-plan":
            target = create_puzzle_book_plan(args.output, args.title, args.age_band, args.pages, args.puzzle_types)
            print(f"Created puzzle-book plan with matching answer key: {target}")
            return
        if args.command == "create-math-workbook-plan":
            target = create_math_workbook_plan(args.output, args.title, args.age_band, args.pages, args.operations)
            print(f"Created mathematics workbook plan with computed answer key: {target}")
            return
        if args.command == "create-storybook-plan":
            characters = json.loads(args.characters_json.read_text(encoding="utf-8")) if args.characters_json else None
            target = create_storybook_plan(args.output, args.title, args.hero, args.friend, args.setting, args.age_band, args.pages, characters)
            print(f"Created general-purpose storybook plan: {target}")
            return
        if args.command == "create-story-plan":
            target = create_story_plan(args.output, args.title, args.hero, args.setting, args.age_band, args.pages)
            print(f"Created original story plan: {target}")
        if args.command == "quality-report":
            report = write_quality_report(args.manifest, args.output)
            print(f"Artwork preflight: {report['pages_passed']}/{report['pages_checked']} pages passed; report: {args.output}")
            if not report["passed"]:
                raise ProductionError("Artwork failed technical quality preflight")
        elif args.command == "validate-book":
            load_manifest(args.manifest)
            print("Book manifest and artwork assets are valid.")
        elif args.command == "generate-fal-art":
            manifest = generate_book_art(args.plan, args.output, args.model_id)
            print(f"Generated fal.ai artwork; manifest awaits quality validation: {manifest}")
        elif args.command == "render-book-plan":
            manifest = render_book_plan(args.plan, args.output)
            print(f"Generated paired local artwork and manifest: {manifest}")
        elif args.command == "create-art-briefs":
            target = create_illustration_briefs(args.manifest, args.output)
            print(f"Created illustration briefs (not rendered artwork): {target}")
        elif args.command == "build-pair":
            original, solution = build_pair(args.manifest, args.output)
            print(f"Created: {original}")
            print(f"Created: {solution}")
    except (ProductionError, FalGenerationError, BookPlanError, ValueError) as exc:
        parser.exit(1, f"Production validation failed: {exc}\n")


if __name__ == "__main__":
    main()
