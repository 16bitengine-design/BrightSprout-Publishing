"""Attach high-resolution page or comic-panel artwork to a validated book plan."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

from brightsprout.book_types import BOOK_PROFILES, load_and_validate_book_plan, validate_book_plan


class ArtworkAssetError(ValueError):
    """Raised when an illustration asset is missing, duplicated or unsuitable."""


TRIM_PIXELS_300_DPI = {
    "A4": (2480, 3508),
    "A5": (1748, 2480),
    "A6": (1240, 1748),
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def attach_page_artwork(
    plan_path: str | Path,
    artwork_dir: str | Path,
    output_path: str | Path,
) -> Path:
    """Attach one image per illustrated page, or one separate image per comic panel."""
    source = Path(plan_path).resolve()
    plan = load_and_validate_book_plan(source)
    source_art = Path(artwork_dir).resolve()
    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    asset_output = target.parent / f"{target.stem}-artwork"
    asset_output.mkdir(parents=True, exist_ok=True)

    trim = plan.get("trim_size", "A5")
    if trim not in TRIM_PIXELS_300_DPI:
        raise ArtworkAssetError(f"Artwork attachment currently supports standard trim sizes, not {trim}")
    required_width, required_height = TRIM_PIXELS_300_DPI[trim]
    illustration_profile = BOOK_PROFILES[plan["category"]]["illustration"]
    seen_hashes: set[str] = set()
    attached = 0

    def attach(owner: dict, filename_stem: str, label: str, *, comic_panel: bool = False) -> None:
        nonlocal attached
        if Path(filename_stem).name != filename_stem or filename_stem in {".", ".."}:
            raise ArtworkAssetError(f"Unsafe artwork filename for {label}: {filename_stem}")
        candidate = next(
            (source_art / f"{filename_stem}{suffix}" for suffix in (".png", ".jpg", ".jpeg")
             if (source_art / f"{filename_stem}{suffix}").is_file()),
            None,
        )
        if candidate is None:
            raise ArtworkAssetError(
                f"Missing artwork for {label}; expected {filename_stem}.png or JPEG"
            )
        try:
            with Image.open(candidate) as image:
                image.verify()
            with Image.open(candidate) as image:
                width, height = image.size
                if comic_panel:
                    if width < 1600 or height < 900:
                        raise ArtworkAssetError(
                            f"{candidate.name} is {width}×{height}; comic panels require at least 1600×900 pixels"
                        )
                    if abs((width / height) - (16 / 9)) > 0.02:
                        raise ArtworkAssetError(f"{candidate.name} aspect ratio must be 16:9 for a comic panel")
                else:
                    if width < required_width or height < required_height:
                        raise ArtworkAssetError(
                            f"{candidate.name} is {width}×{height}; {trim} artwork requires at least "
                            f"{required_width}×{required_height} pixels at 300 DPI"
                        )
                    expected_ratio = required_width / required_height
                    if abs(width / height - expected_ratio) > 0.02:
                        raise ArtworkAssetError(
                            f"{candidate.name} aspect ratio does not match the {trim} portrait page"
                        )
                if image.mode not in {"RGB", "RGBA", "L", "LA"}:
                    raise ArtworkAssetError(f"{candidate.name} has unsupported image mode {image.mode}")
                extrema = image.convert("RGB").getextrema()
                if all(low == high for low, high in extrema):
                    raise ArtworkAssetError(f"{candidate.name} appears to be a blank image")
        except ArtworkAssetError:
            raise
        except Exception as exc:
            raise ArtworkAssetError(f"Could not read artwork file {candidate.name}: {exc}") from exc

        digest = _sha256(candidate)
        if digest in seen_hashes:
            raise ArtworkAssetError(f"Duplicate artwork detected: {candidate.name}")
        seen_hashes.add(digest)
        copied = asset_output / f"{filename_stem}{candidate.suffix.lower()}"
        shutil.copy2(candidate, copied)
        owner["illustration_path"] = copied.relative_to(target.parent).as_posix()
        attached += 1

    if plan["category"] == "comic":
        for page in plan["pages"]:
            panels = page.get("panels", [])
            if not isinstance(panels, list) or not panels:
                raise ArtworkAssetError(f"Comic page {page['page_id']} has no panels to illustrate")
            seen_panel_numbers: set[int] = set()
            for index, panel in enumerate(panels, start=1):
                number = panel.get("panel_number", index)
                if not isinstance(number, int) or isinstance(number, bool) or number < 1:
                    raise ArtworkAssetError(f"{page['page_id']}: panel_number must be a positive integer")
                if number in seen_panel_numbers:
                    raise ArtworkAssetError(f"{page['page_id']}: duplicate panel_number {number}")
                seen_panel_numbers.add(number)
                attach(panel, f"{page['page_id']}-panel-{number}", f"{page['page_id']} panel {number}", comic_panel=True)
    else:
        for page in plan["pages"]:
            requires_art = illustration_profile in {"essential", "recommended"} or bool(
                page.get("illustration_required") or page.get("scene_description")
                or page.get("illustration_brief") or page.get("visual_description")
                or page.get("artwork_brief") or page.get("illustration_prompt")
            )
            if requires_art:
                attach(page, str(page["page_id"]), f"page {page['page_id']}")

    if attached == 0:
        raise ArtworkAssetError("No pages or panels in this plan require illustration assets")
    generation_manifest_path = source_art / "generation-manifest.json"
    generation = {}
    if generation_manifest_path.is_file():
        try:
            generation = json.loads(generation_manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ArtworkAssetError(f"Could not read generation provenance manifest: {exc}") from exc
    provenance = {
        "method": f"{generation.get('provider', 'provider-neutral')} artwork attachment",
        "asset_count": attached,
        "status": "awaiting_visual_and_editorial_review",
    }
    for field in ("provider", "model", "image_size", "estimated_cost_usd", "generated_image_count", "style_reference_used"):
        if field in generation:
            provenance[field] = generation[field]
    if plan["category"] == "comic":
        provenance["asset_granularity"] = "one_illustration_per_panel"
    plan["artwork_provenance"] = provenance
    plan["production_status"] = "draft_with_artwork_assets_attached_requires_visual_review"
    validate_book_plan(plan)
    target.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target
