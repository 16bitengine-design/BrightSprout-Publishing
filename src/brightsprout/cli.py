"""Command-line entry point for BrightSprout Publishing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from brightsprout.illustration_briefs import create_illustration_briefs
from brightsprout.production import ProductionError, build_pair, load_manifest
from brightsprout.procedural_art import render_book_plan
from brightsprout.story_planner import create_story_plan
from brightsprout.generators.storybooks import create_storybook_plan
from brightsprout.generators.colouring_books import create_colouring_book_plan
from brightsprout.generators.math_workbooks import create_math_workbook_plan
from brightsprout.generators.puzzle_books import create_puzzle_book_plan
from brightsprout.generators.specialty_books import (create_early_learning_plan, create_reference_book_plan, create_stem_plan, create_comic_plan)
from brightsprout.generators.additional_books import (create_fairy_tale_plan, create_picture_book_plan, create_beginner_reader_plan, create_chapter_book_plan, create_poetry_book_plan, create_life_skills_plan, create_activity_book_plan, create_reading_comprehension_plan)
from brightsprout.generators.story_illustrations import create_story_illustration_plan
from brightsprout.image_generation import ImageGenerationError, generate_storybook_artwork, generate_page_artwork
from brightsprout.quality import write_quality_report
from brightsprout.book_types import BookPlanError, load_and_validate_book_plan
from brightsprout.layout_renderer import LayoutError, render_book_pdfs
from brightsprout.design_system import render_cover_pdf
from brightsprout.review_package import ReviewPackageError, build_review_package, validate_review_package
from brightsprout.colouring_pipeline import ColouringPipelineError, build_colouring_book, validate_colouring_package
from brightsprout.catalogue_batch import CatalogueBatchError, produce_catalogue_batch, validate_catalogue_batch
from brightsprout.full_wrap_cover import CoverSpecError, render_full_wrap_cover
from brightsprout.artwork_assets import ArtworkAssetError, attach_page_artwork
from brightsprout.procedural_art import render_storybook_artwork
from brightsprout.idea_engine import IdeaEngineError, discover_book_ideas, produce_idea_batch
from brightsprout.commercial_release import CommercialReleaseError, build_commercial_release_package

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
    cadence_path = ROOT / "production" / "production-cadence.json"
    try:
        cadence = json.loads(cadence_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        cadence = {}
    production = spec.get("production_cadence", {})
    checks = {
        "A5 colouring/activity default": trim.get("width_mm") == 148 and trim.get("height_mm") == 210,
        "36-page colouring/activity default": defaults.get("interior_pages") == 36,
        "paired editions retained for colouring/activity products": defaults.get("pairing", {}).get("required") is True,
        "premium fairy-tale/folktale profile": spec.get("book_types", {}).get("fairy_tale_or_folktale", {}).get("premium_pricing_required") is True,
        "general audience ages 0–13": spec.get("catalogue", {}).get("audience_age_min") == 0 and spec.get("catalogue", {}).get("audience_age_max") == 13,
        "broad multi-genre catalogue": len(categories) >= 12,
        "page count is category-specific": spec.get("catalogue", {}).get("page_count_policy") == "category_specific_not_universal",
        "companion editions are optional by category": spec.get("catalogue", {}).get("companion_editions") == "optional_and_category_specific",
        "three-book weekly production target": production.get("weekly_target") == 3 and cadence.get("weekly_target") == 3,
        "one book produced at a time": production.get("maximum_concurrent_books") == 1 and cadence.get("max_concurrent_books") == 1,
        "required solution editions produced with parent": production.get("companion_editions", {}).get("produce_required_solution_or_answer_edition_with_parent_book") is True and cadence.get("companion_policy", {}).get("produced_with_parent_book") is True,
        "solution editions do not count as separate books": production.get("companion_editions", {}).get("count_companion_as_separate_weekly_book") is False and cadence.get("companion_policy", {}).get("counted_as_separate_weekly_book") is False,
        "quality gates cannot be bypassed for weekly target": production.get("completion", {}).get("never_bypass_quality_gates_to_meet_weekly_target") is True and cadence.get("completion_policy", {}).get("do_not_rush_quality_gates_to_meet_weekly_target") is True,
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
    early = sub.add_parser("create-early-learning-plan", help="Create an age-banded early-learning book with an answer guide")
    early.add_argument("--title", default="Little Learners: Letters and Numbers")
    early.add_argument("--age-band", default="3-5", choices=["3-5", "6-8"])
    early.add_argument("--pages", type=int, default=8)
    early.add_argument("--output", type=Path, default=Path("catalogue/early-learning.json"))
    reference = sub.add_parser("create-reference-book-plan", help="Create a knowledge and reference book draft")
    reference.add_argument("--title", default="Discover Our World")
    reference.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    reference.add_argument("--pages", type=int, default=12)
    reference.add_argument("--output", type=Path, default=Path("catalogue/reference-book.json"))
    stem = sub.add_parser("create-stem-plan", help="Create a supervised, safety-reviewed STEM exploration draft")
    stem.add_argument("--title", default="Curious Minds: Safe STEM Explorations")
    stem.add_argument("--age-band", default="6-8", choices=["6-8", "9-10", "11-13"])
    stem.add_argument("--pages", type=int, default=8)
    stem.add_argument("--output", type=Path, default=Path("catalogue/stem-explorations.json"))
    comic = sub.add_parser("create-comic-plan", help="Create a panel-by-panel comic script with art placeholders")
    comic.add_argument("--title", default="Maya and Kito: The Garden Mystery")
    comic.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    comic.add_argument("--pages", type=int, default=8)
    comic.add_argument("--output", type=Path, default=Path("catalogue/comic-plan.json"))
    folktale = sub.add_parser("create-fairy-tale-plan", help="Create a complete 36+ page fairy-tale or folktale draft")
    folktale.add_argument("--title", default="The Little River's Big Journey")
    folktale.add_argument("--hero", default="elephant", choices=["elephant", "lion", "giraffe", "rabbit", "turtle", "monkey", "bird", "fox", "bear"])
    folktale.add_argument("--setting", default="African woodland")
    folktale.add_argument("--age-band", default="5-7", choices=["3-5", "5-7", "7-9", "9-12"])
    folktale.add_argument("--pages", type=int, default=36)
    folktale.add_argument("--output", type=Path, default=Path("catalogue/fairy-tale.json"))
    picture = sub.add_parser("create-picture-book-plan", help="Create a highly illustrated picture-book narrative plan")
    picture.add_argument("--title", default="A Feather for Mina")
    picture.add_argument("--hero", default="Mina")
    picture.add_argument("--friend", default="Toto")
    picture.add_argument("--setting", default="a quiet woodland garden")
    picture.add_argument("--age-band", default="3-5", choices=["0-2", "3-5", "6-8", "9-10", "11-13"])
    picture.add_argument("--pages", type=int, default=12)
    picture.add_argument("--output", type=Path, default=Path("catalogue/picture-book.json"))
    beginner = sub.add_parser("create-beginner-reader-plan", help="Create an early reader with controlled vocabulary")
    beginner.add_argument("--title", default="Mina and the Red Kite")
    beginner.add_argument("--age-band", default="6-8", choices=["3-5", "6-8"])
    beginner.add_argument("--pages", type=int, default=8)
    beginner.add_argument("--output", type=Path, default=Path("catalogue/beginner-reader.json"))
    chapter = sub.add_parser("create-chapter-book-plan", help="Create a middle-grade chapter-book draft")
    chapter.add_argument("--title", default="The Map of Whispering Hill")
    chapter.add_argument("--age-band", default="9-10", choices=["9-10", "11-13"])
    chapter.add_argument("--pages", type=int, default=24)
    chapter.add_argument("--output", type=Path, default=Path("catalogue/chapter-book.json"))
    poetry = sub.add_parser("create-poetry-book-plan", help="Create an original children's poetry collection")
    poetry.add_argument("--title", default="Little Poems for Bright Days")
    poetry.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    poetry.add_argument("--pages", type=int, default=12)
    poetry.add_argument("--output", type=Path, default=Path("catalogue/poetry-book.json"))
    reading = sub.add_parser("create-reading-comprehension-plan", help="Create reading passages with questions and a matched answer guide")
    reading.add_argument("--title", default="Read, Think and Understand")
    reading.add_argument("--age-band", default="6-8", choices=["6-8", "9-10"])
    reading.add_argument("--pages", type=int, default=8)
    reading.add_argument("--output", type=Path, default=Path("catalogue/reading-comprehension.json"))
    life = sub.add_parser("create-life-skills-plan", help="Create scenario-based life-skills lessons and an answer guide")
    life.add_argument("--title", default="Everyday Choices: Life Skills for Kids")
    life.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    life.add_argument("--pages", type=int, default=8)
    life.add_argument("--output", type=Path, default=Path("catalogue/life-skills.json"))
    activity = sub.add_parser("create-activity-book-plan", help="Create selection-based activities and an answer guide")
    activity.add_argument("--title", default="Think, Choose and Explore")
    activity.add_argument("--age-band", default="6-8", choices=["3-5", "6-8", "9-10", "11-13"])
    activity.add_argument("--pages", type=int, default=12)
    activity.add_argument("--output", type=Path, default=Path("catalogue/activity-book.json"))
    colouring_plan = sub.add_parser("create-colouring-book-plan", help="Create a 36–40 page colouring plan with distinct fal.ai illustration briefs")
    colouring_plan.add_argument("--title", default="Colourful Creatures: Forest Friends")
    colouring_plan.add_argument("--hero", default="elephant")
    colouring_plan.add_argument("--setting", default="East African woodland")
    colouring_plan.add_argument("--age-band", default="5-7", choices=["3-5", "5-7", "7-9", "9-12", "11-13"])
    colouring_plan.add_argument("--pages", type=int, default=36)
    colouring_plan.add_argument("--output", type=Path, default=Path("catalogue/colouring-book-plan.json"))
    release = sub.add_parser("build-commercial-release", help="Assemble a release ZIP only after all human and printer gates pass")
    release.add_argument("--plan", type=Path, required=True)
    release.add_argument("--interior-pdf", type=Path, required=True)
    release.add_argument("--full-wrap-pdf", type=Path, required=True)
    release.add_argument("--printer-spec", type=Path, required=True)
    release.add_argument("--signoffs", type=Path, required=True)
    release.add_argument("--pdf-preflight-report", type=Path, required=True)
    release.add_argument("--output", type=Path, default=Path("build/commercial-release"))
    discover_ideas = sub.add_parser("discover-book-ideas", help="Discover fresh curated book concepts without repeating issued ideas")
    discover_ideas.add_argument("--count", type=int, default=16)
    discover_ideas.add_argument("--seed", type=int, default=2026)
    discover_ideas.add_argument("--ledger", type=Path, default=Path("production/idea-ledger.json"))
    discover_ideas.add_argument("--output", type=Path, default=Path("build/book-ideas.json"))
    produce_ideas = sub.add_parser("produce-idea-batch", help="Turn a discovered idea queue into validated book review packages")
    produce_ideas.add_argument("ideas", type=Path)
    produce_ideas.add_argument("--output", type=Path, default=Path("build/idea-batch"))
    batch = sub.add_parser("produce-catalogue-batch", help="Automatically generate review drafts across supported book families")
    batch.add_argument("--output", type=Path, default=Path("build/catalogue-batch"))
    batch_check = sub.add_parser("validate-catalogue-batch", help="Validate every review package in an automated catalogue batch")
    batch_check.add_argument("directory", type=Path)
    colouring = sub.add_parser("build-colouring-book", help="Generate paired colouring artwork, run preflight and assemble A5 PDFs")
    colouring.add_argument("plan", type=Path)
    colouring.add_argument("--output", type=Path, default=Path("build/colouring-review"))
    colouring_check = sub.add_parser("validate-colouring-package", help="Verify a paired colouring-book review package")
    colouring_check.add_argument("package", type=Path)
    render_story_art = sub.add_parser("render-storybook-artwork", help="Disabled: local geometric art does not meet the required storybook illustration standard")
    render_story_art.add_argument("plan", type=Path)
    render_story_art.add_argument("--output-dir", type=Path, default=Path("build/storybook-artwork"))
    render_story_art.add_argument("--output-plan", type=Path, default=Path("build/storybook-artwork/plan-with-artwork.json"))
    attach_art = sub.add_parser("attach-page-artwork", help="Attach high-resolution page illustrations from a local asset folder")
    attach_art.add_argument("plan", type=Path)
    attach_art.add_argument("--artwork-dir", type=Path, required=True)
    attach_art.add_argument("--output", type=Path, default=Path("build/plan-with-artwork.json"))
    full_cover = sub.add_parser("render-full-wrap-cover", help="Render a back/spine/front cover proof using printer measurements")
    full_cover.add_argument("plan", type=Path)
    full_cover.add_argument("--printer-spec", type=Path, required=True)
    full_cover.add_argument("--output", type=Path, default=Path("build/full-wrap-cover-proof.pdf"))
    package = sub.add_parser("build-review-package", help="Build an integrity-checked draft package for editorial review")
    package.add_argument("plan", type=Path)
    package.add_argument("--output", type=Path, default=Path("build/review-package"))
    package_check = sub.add_parser("validate-review-package", help="Verify a review package and its PDF checksums")
    package_check.add_argument("package", type=Path)
    cover = sub.add_parser("render-book-cover", help="Create a themed front-cover design proof")
    cover.add_argument("plan", type=Path)
    cover.add_argument("--output", type=Path, default=Path("build/cover-proof.pdf"))
    pdf = sub.add_parser("render-book-pdfs", help="Render general-purpose book plans as draft interior PDFs")
    pdf.add_argument("plan", type=Path)
    pdf.add_argument("--output", type=Path, default=Path("build/pdfs"))
    pdf.add_argument("--require-artwork", action="store_true", help="Block PDF rendering unless every required illustration passes technical preflight")
    story_art = sub.add_parser("create-story-illustration-plan", help="Create page prompts and character reference sheets for a storybook plan")
    story_art.add_argument("plan", type=Path)
    story_art.add_argument("--output", type=Path, default=Path("build/story-illustration-plan.json"))
    generate_art = sub.add_parser("generate-storybook-artwork", help="Generate premium fal.ai storybook illustrations with a cost cap")
    generate_art.add_argument("brief", type=Path)
    generate_art.add_argument("--output-dir", type=Path, default=Path("build/generated-storybook-art"))
    generate_art.add_argument("--max-images", type=int, default=40)
    generate_art.add_argument("--max-estimated-cost-usd", type=float, default=10.0)
    generate_art.add_argument("--style-reference", type=Path, default=None)
    generate_book_art = sub.add_parser("generate-book-artwork", help="Generate and attach page-specific fal.ai illustrations for a complete book plan")
    generate_book_art.add_argument("plan", type=Path)
    generate_book_art.add_argument("--output-dir", type=Path, default=Path("build/generated-book-art"))
    generate_book_art.add_argument("--output-plan", type=Path, default=Path("build/plan-with-generated-artwork.json"))
    generate_book_art.add_argument("--max-images", type=int, default=40)
    generate_book_art.add_argument("--max-estimated-cost-usd", type=float, default=2.0)
    generate_book_art.add_argument("--style-reference", type=Path, default=None)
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
        if args.command == "create-early-learning-plan":
            target = create_early_learning_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created early-learning plan and answer guide: {target}")
            return
        if args.command == "create-reference-book-plan":
            target = create_reference_book_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created knowledge/reference plan (fact-checking required): {target}")
            return
        if args.command == "create-stem-plan":
            target = create_stem_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created supervised STEM exploration plan: {target}")
            return
        if args.command == "create-comic-plan":
            target = create_comic_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created comic script plan (art not rendered): {target}")
            return
        if args.command == "create-fairy-tale-plan":
            target = create_fairy_tale_plan(args.output, args.title, args.hero, args.setting, args.age_band, args.pages)
            print(f"Created complete fairy-tale/folktale draft: {target}")
            return
        if args.command == "create-picture-book-plan":
            target = create_picture_book_plan(args.output, args.title, args.hero, args.friend, args.setting, args.age_band, args.pages)
            print(f"Created picture-book narrative plan: {target}")
            return
        if args.command == "create-beginner-reader-plan":
            target = create_beginner_reader_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created beginner-reader plan: {target}")
            return
        if args.command == "create-chapter-book-plan":
            target = create_chapter_book_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created chapter-book draft: {target}")
            return
        if args.command == "create-poetry-book-plan":
            target = create_poetry_book_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created poetry-book draft: {target}")
            return
        if args.command == "create-reading-comprehension-plan":
            target = create_reading_comprehension_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created reading-comprehension plan and answer guide: {target}")
            return
        if args.command == "create-life-skills-plan":
            target = create_life_skills_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created life-skills plan and answer guide: {target}")
            return
        if args.command == "create-activity-book-plan":
            target = create_activity_book_plan(args.output, args.title, args.age_band, args.pages)
            print(f"Created activity-book plan and answer guide: {target}")
            return
        if args.command == "create-colouring-book-plan":
            target = create_colouring_book_plan(args.output, args.title, args.hero, args.setting, args.age_band, args.pages)
            print(f"Created colouring-book plan (artwork not generated): {target}")
            return
        if args.command == "discover-book-ideas":
            target = discover_book_ideas(args.count, args.seed, args.ledger, args.output)
            print(f"Discovered fresh book ideas: {target}")
            return
        if args.command == "produce-idea-batch":
            archive = produce_idea_batch(args.ideas, args.output)
            print(f"Created validated idea-driven review batch: {archive}")
            print("Every generated title remains a review draft until all release gates pass.")
            return
        if args.command == "produce-catalogue-batch":
            archive = produce_catalogue_batch(args.output)
            print(f"Created automated starter catalogue: {archive}")
            print("All entries are review drafts; no title is commercially approved.")
            return
        if args.command == "validate-catalogue-batch":
            report = validate_catalogue_batch(args.directory)
            print(f"Catalogue batch passed: {report['book_count']} unique review drafts; release remains blocked.")
            return
        if args.command == "build-colouring-book":
            archive = build_colouring_book(args.plan, args.output)
            print(f"Created paired colouring-book review package: {archive}")
            print("Fal.ai paired artwork passed technical preflight only; artistic and print approval remain outstanding.")
            return
        if args.command == "validate-colouring-package":
            report = validate_colouring_package(args.package)
            print(f"Colouring review package passed: {report['pages']} pages; commercial release remains blocked.")
            return
        if args.command == "render-storybook-artwork":
            target = render_storybook_artwork(args.plan, args.output_dir, args.output_plan)
            print(f"Created illustrated draft plan: {target}")
            print("Procedural artwork is not commercially approved; visual review remains mandatory.")
            return
        if args.command == "attach-page-artwork":
            target = attach_page_artwork(args.plan, args.artwork_dir, args.output)
            print(f"Attached high-resolution illustrations to: {target}")
            print("Assets are attached but remain subject to visual and editorial review.")
            return
        if args.command == "render-full-wrap-cover":
            target = render_full_wrap_cover(args.plan, args.printer_spec, args.output)
            print(f"Created printer-profile cover layout proof: {target}")
            print("This is not a print-ready cover; final artwork and printer approval are still required.")
            return
        if args.command == "build-commercial-release":
            archive = build_commercial_release_package(
                args.plan, args.interior_pdf, args.full_wrap_pdf,
                args.printer_spec, args.signoffs, args.pdf_preflight_report, args.output,
            )
            print(f"Commercial release package assembled: {archive}")
            return
        if args.command == "build-review-package":
            archive = build_review_package(args.plan, args.output)
            print(f"Created integrity-checked review package: {archive}")
            print("Package is a review draft, not a commercially approved or printer-ready release.")
            return
        if args.command == "validate-review-package":
            report = validate_review_package(args.package)
            print(f"Review package passed: {report['files_checked']} files checked; commercial release remains blocked.")
            return
        if args.command == "render-book-cover":
            target = render_cover_pdf(args.plan, args.output)
            print(f"Created cover design proof: {target}")
            print("The artwork area is a placeholder; this is not a print-ready full-wrap cover.")
            return
        if args.command == "render-book-pdfs":
            outputs = render_book_pdfs(args.plan, args.output, require_artwork=args.require_artwork)
            for output in outputs:
                print(f"Created {'artwork-complete technical-review' if args.require_artwork else 'draft layout-review'} PDF: {output}")
            if args.require_artwork:
                print("All required illustrations passed technical preflight; human visual, editorial, educational and print approval are still required.")
            else:
                print("These PDFs are layout proofs only; placeholders may appear and they are not production files.")
            return
        if args.command == "create-story-illustration-plan":
            target = create_story_illustration_plan(args.plan, args.output)
            print(f"Created story illustration prompt package (not rendered artwork): {target}")
            return
        if args.command == "generate-storybook-artwork":
            target = generate_storybook_artwork(
                args.brief, args.output_dir,
                max_images=args.max_images,
                max_estimated_cost_usd=args.max_estimated_cost_usd,
                style_reference=args.style_reference,
            )
            print(f"Generated storybook artwork assets and manifest: {target}")
            print("Artwork still requires visual, story-continuity and print review.")
            return
        if args.command == "generate-book-artwork":
            manifest = generate_page_artwork(
                args.plan, args.output_dir,
                max_images=args.max_images,
                max_estimated_cost_usd=args.max_estimated_cost_usd,
                style_reference=args.style_reference,
            )
            attached = attach_page_artwork(args.plan, args.output_dir, args.output_plan)
            print(f"Generated page illustrations: {manifest}")
            print(f"Attached page illustrations to plan: {attached}")
            print("Artwork is embedded-ready but still requires visual, editorial and print review.")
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
    except (ProductionError, BookPlanError, LayoutError, ReviewPackageError, ColouringPipelineError, CatalogueBatchError, CoverSpecError, ArtworkAssetError, ImageGenerationError, CommercialReleaseError, ValueError) as exc:
        parser.exit(1, f"Production validation failed: {exc}\n")


if __name__ == "__main__":
    main()
