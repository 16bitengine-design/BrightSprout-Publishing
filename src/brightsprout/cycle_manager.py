"""Persistent, one-book-at-a-time publishing cycles for BrightSprout.

A field is advanced only after its book and all required companion outputs pass
release validation. This module deliberately refuses to skip fields with no
eligible idea or an unfinished reservation.
"""
from __future__ import annotations

import json
import hashlib
from datetime import date
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from brightsprout.idea_engine import IDEA_TEMPLATES, _create_plan
from brightsprout.book_types import BOOK_PROFILES
from brightsprout.image_generation import generate_page_artwork, generate_cover_artwork
from brightsprout.artwork_assets import attach_page_artwork
from brightsprout.review_package import build_review_package, validate_review_package
from brightsprout.colouring_pipeline import build_colouring_book, validate_colouring_package


class CycleError(ValueError):
    """Raised when a publishing-cycle transition would violate policy."""


FIELDS: tuple[dict[str, Any], ...] = (
    {"id": "picture_books", "categories": ["picture_book"], "generators": ["picture_book"]},
    {"id": "storybooks", "categories": ["storybook"], "generators": ["storybook"]},
    {"id": "fairy_tales", "categories": ["fairy_tale_folktale"], "generators": ["fairy_tale"]},
    {"id": "early_learning", "categories": ["early_learning"], "generators": ["early_learning"]},
    {"id": "mathematics", "categories": ["educational"], "generators": ["math_workbook"]},
    {"id": "reading", "categories": ["beginner_reader", "educational"], "generators": ["beginner_reader", "reading_comprehension"]},
    {"id": "puzzles", "categories": ["puzzle"], "generators": ["puzzle"]},
    {"id": "activities", "categories": ["activity"], "generators": ["activity"]},
    {"id": "colouring", "categories": ["colouring"], "generators": ["colouring_book"]},
    {"id": "chapter_books", "categories": ["chapter_book"], "generators": ["chapter_book"]},
    {"id": "poetry", "categories": ["poetry_rhymes"], "generators": ["poetry"]},
    {"id": "life_skills", "categories": ["life_skills"], "generators": ["life_skills"]},
    {"id": "knowledge_reference", "categories": ["knowledge_reference"], "generators": ["reference"]},
    {"id": "stem", "categories": ["stem_exploration"], "generators": ["stem"]},
    {"id": "comics", "categories": ["comic"], "generators": ["comic"]},
)
FIELD_IDS = tuple(field["id"] for field in FIELDS)
WEEKLY_TARGET = 3


def _read(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    try:
        value = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CycleError(f"Cannot read cycle state {target}: {exc}") from exc
    if value.get("schema_version") != 1 or not isinstance(value.get("cycles"), list):
        raise CycleError("Unsupported or malformed cycle state")
    return value


def _write(path: str | Path, state: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)


def new_state() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "current_cycle": 1,
        "weekly_target": WEEKLY_TARGET,
        "max_concurrent_books": 1,
        "cycles": [{"cycle": 1, "fields": {
            field_id: {"status": "pending", "idea_id": None, "title": None,
                       "attempts": 0, "package_path": None, "completed_on": None}
            for field_id in FIELD_IDS
        }}],
        "active_reservation": None,
        "completed_by_week": {},
        "history": [],
    }


def _current(state: dict[str, Any]) -> dict[str, Any]:
    cycle = next((item for item in state["cycles"] if item["cycle"] == state["current_cycle"]), None)
    if cycle is None:
        raise CycleError("Current cycle is missing from the ledger")
    return cycle


def _start_next_cycle_if_ready(state: dict[str, Any]) -> None:
    current = _current(state)
    if not all(item["status"] == "completed" for item in current["fields"].values()):
        return
    number = state["current_cycle"] + 1
    state["current_cycle"] = number
    state["cycles"].append({"cycle": number, "fields": {
        field_id: {"status": "pending", "idea_id": None, "title": None,
                   "attempts": 0, "package_path": None, "completed_on": None}
        for field_id in FIELD_IDS
    }})


def _content_fingerprint(idea: dict[str, Any]) -> str:
    """Fingerprint the educational/story substance, not a title or cosmetic variant."""
    fields = ("category", "generator", "concept", "learning_objective")
    normalized = {
        key: " ".join(str(idea.get(key, "")).casefold().split())
        for key in fields
    }
    if not normalized["concept"] or not normalized["learning_objective"]:
        raise CycleError("Every production idea needs a substantive concept and learning objective")
    payload = json.dumps(normalized, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _generated_plan_fingerprint(plan: dict[str, Any]) -> str:
    """Hash actual page content while ignoring title and generated page identifiers."""
    payload = {
        "category": plan.get("category"),
        "age_range": plan.get("age_range"),
        "pages": [
            {key: value for key, value in page.items() if key not in {"page_id", "page_number"}}
            for page in plan.get("pages", [])
        ],
    }
    if not payload["pages"]:
        raise CycleError("Generated book plan has no page content to fingerprint")
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def reserve_next_book(state_path: str | Path, ideas: list[dict[str, Any]],
                      week_key: str | None = None) -> dict[str, Any]:
    """Reserve the first pending field; never skip an unsupported or failed field."""
    state = _read(state_path) if Path(state_path).exists() else new_state()
    if state.get("active_reservation") is not None:
        raise CycleError("A book is already in progress; finish or fail it before reserving another")
    week = week_key or date.today().isocalendar().week.__str__()
    week = f"{date.today().isocalendar().year}-W{int(week):02d}" if week.isdigit() else week
    if state["completed_by_week"].get(week, 0) >= state["weekly_target"]:
        raise CycleError(f"Weekly completion target of {state['weekly_target']} books has been reached")
    _start_next_cycle_if_ready(state)
    current = _current(state)
    for field in FIELDS:
        record = current["fields"][field["id"]]
        if record["status"] == "completed":
            continue
        if record["status"] == "in_progress":
            raise CycleError(f"Field {field['id']} already has an unfinished book")
        used_ids = {entry.get("idea_id") for entry in state["history"]}
        used_titles = {" ".join(str(entry.get("title", "")).casefold().split()) for entry in state["history"]}
        used_fingerprints = {entry.get("content_fingerprint") for entry in state["history"] if entry.get("content_fingerprint")}
        candidates = []
        for idea in ideas:
            if idea.get("category") not in field["categories"] or idea.get("generator") not in field["generators"]:
                continue
            if idea.get("idea_id") in used_ids:
                continue
            normalized_title = " ".join(str(idea.get("title", "")).casefold().split())
            if not normalized_title or normalized_title in used_titles:
                continue
            fingerprint = _content_fingerprint(idea)
            if fingerprint in used_fingerprints:
                continue
            candidates.append(idea)
        if not candidates:
            raise CycleError(
                f"Cannot advance cycle {state['current_cycle']}: field '{field['id']}' "
                "has no fresh eligible idea. Add a real generator/idea; the field will not be skipped."
            )
        idea = sorted(candidates, key=lambda item: item["idea_id"])[0]
        fingerprint = _content_fingerprint(idea)
        record.update(status="in_progress", idea_id=idea["idea_id"], title=idea["title"],
                      attempts=record["attempts"] + 1)
        state["active_reservation"] = {
            "cycle": state["current_cycle"], "field_id": field["id"],
            "idea_id": idea["idea_id"], "title": idea["title"],
            "content_fingerprint": fingerprint, "reserved_on": date.today().isoformat()
        }
        _write(state_path, state)
        return {"cycle": state["current_cycle"], "field_id": field["id"], "idea": idea}
    raise CycleError("All fields in this cycle are complete; a new cycle can start on the next reservation")



def produce_reserved_book(state_path: str | Path, ideas: list[dict[str, Any]],
                          output_dir: str | Path, week_key: str | None = None) -> dict[str, Any]:
    """Reserve the next field and build its draft package without spending on fal.ai."""
    reservation = reserve_next_book(state_path, ideas, week_key)
    idea = reservation["idea"]
    root = Path(output_dir).resolve()
    plan_dir = root / "plans"
    package_dir = root / "packages" / idea["idea_id"]
    plan_dir.mkdir(parents=True, exist_ok=True)
    try:
        plan_path = _create_plan(idea, plan_dir / f"{idea['idea_id']}.json")
        generated_plan = json.loads(plan_path.read_text(encoding="utf-8"))
        generated_fingerprint = _generated_plan_fingerprint(generated_plan)
        state = _read(state_path)
        prior_fingerprints = {
            item.get("generated_content_fingerprint")
            for item in state["history"]
            if item.get("generated_content_fingerprint")
        }
        if generated_fingerprint in prior_fingerprints:
            raise CycleError(
                "Generated pages duplicate a previously completed book; refusing artwork spend and release packaging"
            )
        state["active_reservation"]["generated_content_fingerprint"] = generated_fingerprint
        _write(state_path, state)
        if idea["generator"] == "colouring_book":
            archive = build_colouring_book(plan_path, package_dir)
            validation = validate_colouring_package(package_dir)
            summary = json.loads((package_dir / "production-summary.json").read_text(encoding="utf-8"))
        else:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            profile = BOOK_PROFILES[plan["category"]]
            for page in plan["pages"]:
                if profile["illustration"] in {"essential", "recommended"} or any(
                    page.get(key) for key in (
                        "illustration_required", "scene_description", "illustration_brief",
                        "visual_description", "artwork_brief", "illustration_prompt",
                    )
                ):
                    page["illustration_required"] = True
            plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            has_page_art_briefs = any(page.get("illustration_required") for page in plan["pages"])
            if has_page_art_briefs:
                artwork_dir = root / "artwork" / idea["idea_id"]
                generate_page_artwork(
                    plan_path, artwork_dir, max_images=40,
                    max_estimated_cost_usd=1.95,
                )
                attached_plan = plan_dir / f"{idea['idea_id']}-with-artwork.json"
                attach_page_artwork(plan_path, artwork_dir, attached_plan)
                plan_path = attached_plan

            # Every real queued title receives dedicated front-cover artwork.
            # The image provider is called only after a book has been reserved.
            cover_dir = plan_dir / f"{idea['idea_id']}-cover-artwork"
            cover_path = generate_cover_artwork(
                plan_path, cover_dir, max_estimated_cost_usd=0.05,
            )
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            plan["cover_artwork_path"] = cover_path.relative_to(plan_path.parent).as_posix()
            plan["cover_artwork_status"] = "generated_pending_visual_editorial_review"
            plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            archive = build_review_package(plan_path, package_dir)
            validation = validate_review_package(package_dir)
            summary = json.loads((package_dir / "package-manifest.json").read_text(encoding="utf-8"))
        return {
            "cycle": reservation["cycle"],
            "field_id": reservation["field_id"],
            "idea_id": idea["idea_id"],
            "title": idea["title"],
            "plan_path": str(plan_path),
            "package_dir": str(package_dir),
            "archive_path": str(archive),
            "validation": validation,
            "commercially_ready": summary.get("commercially_ready") is True,
            "release_gates": summary.get("release_gates", summary.get("release_blockers")),
            "status": "draft_built_pending_release_gates",
        }
    except Exception as exc:
        fail_book(state_path, f"Draft production failed: {exc}")
        raise


def complete_book(state_path: str | Path, package_path: str, release_report: dict[str, Any],
                  completed_on: str | None = None, week_key: str | None = None) -> dict[str, Any]:
    """Count one parent book only when every required output has passed."""
    state = _read(state_path)
    reservation = state.get("active_reservation")
    if not reservation:
        raise CycleError("There is no active book reservation to complete")
    if release_report.get("passed") is not True or release_report.get("all_required_outputs_passed") is not True:
        raise CycleError("Release report must confirm passed=true and all_required_outputs_passed=true")
    if release_report.get("commercially_ready") is not True:
        raise CycleError("A review-only draft cannot complete a publishing-cycle turn")
    package_root = Path(package_path)
    if not package_root.is_dir():
        raise CycleError("Completion requires a verified package directory, not a draft label or archive path")
    manifest_path = next(
        (candidate for candidate in (
            package_root / "production-summary.json",
            package_root / "package-manifest.json",
        ) if candidate.is_file()),
        None,
    )
    if manifest_path is None:
        raise CycleError("Package is missing its production summary or package manifest")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if manifest.get("commercially_ready") is not True:
        raise CycleError("The package itself is not marked commercially ready")
    expected_digest = hashlib.sha256(manifest_bytes).hexdigest()
    if release_report.get("manifest_sha256") != expected_digest:
        raise CycleError("Release report does not match the verified package manifest")
    gates = manifest.get("release_gates", {})
    if gates and any(value not in {"passed", "not_required", "not_applicable"} for value in gates.values()):
        raise CycleError("One or more package release gates remain incomplete")
    if manifest.get("release_blockers"):
        raise CycleError("Package still contains release blockers")

    # A release report cannot turn a JSON declaration into a finished book.
    # Verify every packaged file and every PDF page count from disk.
    records = manifest.get("files")
    if not isinstance(records, list) or not records:
        raise CycleError("Release package must enumerate its actual deliverable files and checksums")
    verified_pdf_paths: list[Path] = []
    for item in records:
        relative = Path(str(item.get("path", "")))
        if relative.is_absolute() or ".." in relative.parts:
            raise CycleError("Release package contains an unsafe file path")
        actual = (package_root / relative).resolve()
        if package_root.resolve() not in actual.parents or not actual.is_file():
            raise CycleError(f"Release package file is missing: {relative}")
        if hashlib.sha256(actual.read_bytes()).hexdigest() != item.get("sha256"):
            raise CycleError(f"Release package file checksum mismatch: {relative}")
        if actual.suffix.lower() == ".pdf":
            try:
                actual_pages = len(PdfReader(str(actual)).pages)
            except Exception as exc:
                raise CycleError(f"Release PDF is unreadable: {relative}") from exc
            if actual_pages < 1 or item.get("page_count") != actual_pages:
                raise CycleError(f"Release PDF page count is missing or incorrect: {relative}")
            verified_pdf_paths.append(actual)

    if not verified_pdf_paths:
        raise CycleError("Release package contains no verified PDF deliverables")
    interior_pdfs = [
        item for item in verified_pdf_paths
        if any(token in item.name.lower() for token in ("interior", "original", "answer", "solution", "companion"))
    ]
    if not interior_pdfs:
        raise CycleError("Release package is missing its finished interior PDF")
    full_wrap_pdfs = [
        item for item in verified_pdf_paths
        if any(token in item.name.lower() for token in ("full-wrap", "full_wrap", "fullwrap"))
    ]
    if not full_wrap_pdfs:
        raise CycleError("Release package is missing its printer-profile full-wrap cover PDF")
    try:
        if not PdfReader(str(full_wrap_pdfs[0])).pages[0].images:
            raise CycleError("Full-wrap cover PDF does not embed final cover artwork")
    except CycleError:
        raise
    except Exception as exc:
        raise CycleError("Full-wrap cover PDF is unreadable or has no embedded artwork") from exc
    if manifest.get("companion_page_count", 0) > 0 and len(interior_pdfs) < 2:
        raise CycleError("Required companion edition PDF is missing from the release package")
    if manifest.get("category") in {"picture_book", "storybook", "fairy_tale_folktale", "beginner_reader", "comic"}:
        page_count = manifest.get("interior_page_count")
        attached = manifest.get("illustration_pages_with_assets")
        embedded = manifest.get("illustration_pages_with_embedded_images")
        if not isinstance(page_count, int) or attached != page_count or embedded != page_count:
            raise CycleError(
                "Illustrated book release requires a unique illustration embedded on every interior page"
            )

    day = completed_on or date.today().isoformat()
    week = week_key or f"{date.fromisoformat(day).isocalendar().year}-W{date.fromisoformat(day).isocalendar().week:02d}"
    cycle = next(item for item in state["cycles"] if item["cycle"] == reservation["cycle"])
    record = cycle["fields"][reservation["field_id"]]
    record.update(status="completed", package_path=package_path, completed_on=day)
    state["history"].append({"cycle": reservation["cycle"], "field_id": reservation["field_id"],
                             "idea_id": reservation["idea_id"], "title": reservation["title"],
                             "content_fingerprint": reservation.get("content_fingerprint"),
                             "generated_content_fingerprint": reservation.get("generated_content_fingerprint"),
                             "package_path": package_path, "completed_on": day})
    state["completed_by_week"][week] = state["completed_by_week"].get(week, 0) + 1
    state["active_reservation"] = None
    _start_next_cycle_if_ready(state)
    _write(state_path, state)
    return {"completed_book_count": state["completed_by_week"][week],
            "cycle": state["current_cycle"], "completed_field": reservation["field_id"]}


def fail_book(state_path: str | Path, reason: str) -> None:
    """Release a failed reservation for retry without completing its field."""
    state = _read(state_path)
    reservation = state.get("active_reservation")
    if not reservation:
        raise CycleError("There is no active reservation to fail")
    cycle = next(item for item in state["cycles"] if item["cycle"] == reservation["cycle"])
    record = cycle["fields"][reservation["field_id"]]
    record.update(status="pending", last_failure=reason)
    state["active_reservation"] = None
    _write(state_path, state)


def cycle_status(state_path: str | Path) -> dict[str, Any]:
    state = _read(state_path) if Path(state_path).exists() else new_state()
    current = _current(state)
    return {"cycle": state["current_cycle"],
            "completed_fields": [key for key, value in current["fields"].items() if value["status"] == "completed"],
            "pending_fields": [key for key, value in current["fields"].items() if value["status"] == "pending"],
            "active_reservation": state["active_reservation"],
            "completed_by_week": state["completed_by_week"]}


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(prog="brightsprout-cycle")
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status")
    status.add_argument("--state", type=Path, default=Path("production/cycle-state.json"))
    reserve = commands.add_parser("reserve")
    reserve.add_argument("--state", type=Path, default=Path("production/cycle-state.json"))
    reserve.add_argument("--ideas", type=Path, default=Path("build/book-ideas.json"))
    reserve.add_argument("--week")
    produce = commands.add_parser("produce")
    produce.add_argument("--state", type=Path, default=Path("production/cycle-state.json"))
    produce.add_argument("--ideas", type=Path, default=None)
    produce.add_argument("--output", type=Path, default=Path("build/cycle-production"))
    produce.add_argument("--week")
    complete = commands.add_parser("complete")
    complete.add_argument("--state", type=Path, default=Path("production/cycle-state.json"))
    complete.add_argument("--package", required=True)
    complete.add_argument("--report", type=Path, required=True)
    complete.add_argument("--week")
    fail = commands.add_parser("fail")
    fail.add_argument("--state", type=Path, default=Path("production/cycle-state.json"))
    fail.add_argument("--reason", required=True)
    args = parser.parse_args()
    try:
        if args.command == "status":
            print(json.dumps(cycle_status(args.state), indent=2))
        elif args.command == "reserve":
            payload = json.loads(args.ideas.read_text(encoding="utf-8"))
            print(json.dumps(reserve_next_book(args.state, payload["ideas"], args.week), indent=2))
        elif args.command == "produce":
            if args.ideas is not None:
                payload = json.loads(args.ideas.read_text(encoding="utf-8"))
                ideas = payload["ideas"]
            else:
                ideas = list(IDEA_TEMPLATES)
            print(json.dumps(produce_reserved_book(args.state, ideas, args.output, args.week), indent=2))
        elif args.command == "complete":
            report = json.loads(args.report.read_text(encoding="utf-8"))
            print(json.dumps(complete_book(args.state, args.package, report, week_key=args.week), indent=2))
        elif args.command == "fail":
            fail_book(args.state, args.reason)
            print("Reservation released; the same field remains pending for retry.")
    except (CycleError, OSError, json.JSONDecodeError, KeyError) as exc:
        parser.exit(1, f"Cycle operation blocked: {exc}\n")


if __name__ == "__main__":
    main()
