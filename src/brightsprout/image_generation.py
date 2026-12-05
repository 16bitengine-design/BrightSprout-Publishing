"""fal.ai FLUX.2 Flash illustration backend; never used for text or layout work."""
from __future__ import annotations

import base64
import json
import math
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

MODEL = "fal-ai/flux-2/flash"
EDIT_MODEL = "fal-ai/flux-2/flash/edit"
PRICE_PER_MEGAPIXEL_USD = 0.005
OUTPUT_SIZE = (1444, 2048)
A5_PIXELS = (1748, 2480)


class ImageGenerationError(RuntimeError):
    """Raised when fal.ai cannot produce a valid illustration."""


def _data_uri(path: Path) -> str:
    with Image.open(path) as image:
        image.verify()
    mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def _post_json(endpoint: str, payload: dict, api_key: str) -> dict:
    request = urllib.request.Request(
        f"https://fal.run/{endpoint}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Key {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            if exc.code in {429, 500, 502, 503, 504} and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise ImageGenerationError(f"fal.ai returned HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise ImageGenerationError(f"fal.ai request failed: {exc}") from exc
    raise ImageGenerationError("fal.ai request failed after retries.")


def _request_image(prompt: str, api_key: str, references: list[Path] | None = None) -> bytes:
    refs = references or []
    if len(refs) > 4:
        raise ImageGenerationError("FLUX.2 Flash supports at most four reference images per request.")
    payload = {
        "prompt": prompt,
        "image_size": {"width": OUTPUT_SIZE[0], "height": OUTPUT_SIZE[1]},
        "num_images": 1,
        "output_format": "png",
        "enable_safety_checker": True,
        "enable_prompt_expansion": True,
    }
    endpoint = MODEL
    if refs:
        endpoint = EDIT_MODEL
        payload["image_urls"] = [_data_uri(path) for path in refs]
    result = _post_json(endpoint, payload, api_key)
    images = result.get("images") or []
    if not images or not images[0].get("url"):
        raise ImageGenerationError("fal.ai returned no image URL.")
    image_request = urllib.request.Request(images[0]["url"], headers={"User-Agent": "BrightSprout-Publishing/1.0"})
    try:
        with urllib.request.urlopen(image_request, timeout=180) as response:
            raw = response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise ImageGenerationError(f"Could not download generated illustration: {exc}") from exc
    if not raw:
        raise ImageGenerationError("fal.ai returned an empty image file.")
    return raw


def _prepare_a5(source: Path, destination: Path) -> None:
    """Crop to A5 portrait and export the exact 300-DPI pixel canvas."""
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        target_ratio = A5_PIXELS[0] / A5_PIXELS[1]
        width, height = image.size
        if width / height > target_ratio:
            new_width = round(height * target_ratio)
            left = (width - new_width) // 2
            image = image.crop((left, 0, left + new_width, height))
        else:
            new_height = round(width / target_ratio)
            top = (height - new_height) // 2
            image = image.crop((0, top, width, top + new_height))
        image.resize(A5_PIXELS, Image.Resampling.LANCZOS).save(
            destination, format="PNG", dpi=(300, 300), optimize=True
        )


def estimate_cost_usd(image_count: int, reference_images_per_request: int = 0) -> float:
    """Conservative estimate: output megapixels plus 1MP per edit reference."""
    output_mp = OUTPUT_SIZE[0] * OUTPUT_SIZE[1] / 1_000_000
    return image_count * (output_mp + reference_images_per_request) * PRICE_PER_MEGAPIXEL_USD


def generate_storybook_artwork(
    brief_path: str | Path,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    max_images: int = 40,
    max_estimated_cost_usd: float = 10.0,
    style_reference: str | Path | None = None,
) -> Path:
    """Generate character sheets first, then page art using reference-conditioned edits."""
    key = api_key or os.environ.get("FAL_KEY")
    if not key:
        raise ImageGenerationError("Set FAL_KEY in the environment or GitHub Actions Secrets.")
    source = Path(brief_path)
    try:
        brief = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ImageGenerationError(f"Could not read illustration brief: {exc}") from exc
    pages = brief.get("pages")
    sheets = brief.get("character_reference_sheets", [])
    if not isinstance(pages, list) or not pages:
        raise ImageGenerationError("Illustration brief contains no page prompts.")
    if not isinstance(sheets, list):
        raise ImageGenerationError("character_reference_sheets must be a list.")
    count = len(pages) + len(sheets)
    if count > max_images:
        raise ImageGenerationError(f"Request needs {count} images, above the configured limit of {max_images}.")
    style_path = Path(style_reference) if style_reference else None
    if style_path and not style_path.is_file():
        raise ImageGenerationError(f"Style reference image does not exist: {style_path}")
    # Character sheets use text-to-image; page images use one style image and up to
    # three character sheets so the edit endpoint stays within its four-image limit.
    reference_count = min(4, (1 if style_path else 0) + min(3, len(sheets))) if pages else 0
    estimate = count * OUTPUT_SIZE[0] * OUTPUT_SIZE[1] / 1_000_000 * PRICE_PER_MEGAPIXEL_USD
    estimate += len(pages) * reference_count * PRICE_PER_MEGAPIXEL_USD
    if estimate > max_estimated_cost_usd:
        raise ImageGenerationError(
            f"Estimated image cost is ${estimate:.2f}, above the configured cap of ${max_estimated_cost_usd:.2f}."
        )

    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    character_paths: list[Path] = []
    for index, sheet in enumerate(sheets, start=1):
        name = str(sheet.get("character_id") or sheet.get("name") or f"character-{index}")
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name).strip("-")
        if not safe:
            safe = f"character-{index}"
        raw_path, final_path = target / f".{safe}-raw.png", target / f"{safe}-reference.png"
        prompt = (
            "Create an original premium children's picture-book character model sheet. "
            "Show one clearly identifiable character in front, side and three-quarter views, "
            "with expressive face studies and varied active full-body poses. Natural appealing "
            "anatomy, distinctive silhouette, refined painterly storybook finish, cohesive palette. "
            "Plain clean light background. No labels, text, watermark or border. "
            f"Character details: {sheet.get('prompt', '')}"
        )
        raw_path.write_bytes(_request_image(prompt, key))
        _prepare_a5(raw_path, final_path)
        raw_path.unlink(missing_ok=True)
        character_paths.append(final_path)

    references: list[Path] = []
    if style_path:
        references.append(style_path)
    references.extend(character_paths[: max(0, 4 - len(references))])
    for page in pages:
        page_id = str(page.get("page_id", "")).strip()
        if not page_id or Path(page_id).name != page_id or page_id in {".", ".."}:
            raise ImageGenerationError(f"Unsafe or missing page_id: {page_id!r}")
        raw_path, final_path = target / f".{page_id}-raw.png", target / f"{page_id}.png"
        prompt = (
            "Create an original premium children's storybook interior illustration. "
            "A fully realised narrative moment, expressive character acting, believable child-friendly "
            "anatomy, distinctive faces, immersive story-specific environment, layered depth, natural "
            "cinematic light, rich tactile painterly detail, harmonious colours and a strong focal point. "
            "Use the supplied character reference images to preserve each character's identity, face, "
            "proportions, colours and clothing; do not redesign them. Show a clear action, not a posed "
            "character portrait. Vary camera angle, distance and staging across pages. Keep important "
            "action away from trim edges and respect the text-safe area. No text, captions, lettering, "
            "logo, watermark, border or page number. Entirely original; do not imitate existing artists "
            "or copyrighted characters. "
            f"BOOK: {brief.get('title', '')}. PAGE: {page.get('page_number', '')}. "
            f"SCENE: {page.get('scene_description', '')}. "
            f"TEXT SAFE AREA: {page.get('text_safe_area', 'as composition allows')}. "
            f"ART DIRECTION: {page.get('prompt', '')}"
        )
        raw_path.write_bytes(_request_image(prompt, key, references[:4]))
        _prepare_a5(raw_path, final_path)
        raw_path.unlink(missing_ok=True)

    manifest = {
        "provider": "fal.ai",
        "model": MODEL,
        "edit_model": EDIT_MODEL,
        "output_dimensions": list(OUTPUT_SIZE),
        "final_dimensions": list(A5_PIXELS),
        "price_per_megapixel_usd": PRICE_PER_MEGAPIXEL_USD,
        "estimated_cost_usd": round(estimate, 4),
        "generated_image_count": count,
        "page_artwork_count": len(pages),
        "character_reference_count": len(sheets),
        "artwork_status": "generated_assets_pending_visual_review",
        "style_reference_used": bool(style_path),
        "reference_images_used_for_page_art": len(references),
        "assets": [f"{page['page_id']}.png" for page in pages],
    }
    manifest_path = target / "generation-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def _page_art_context(page: dict) -> str:
    """Build illustration context from page content without inventing book text."""
    values = []
    for key in (
        "scene_description", "illustration_brief", "visual_description",
        "artwork_brief", "illustration_prompt", "heading", "scenario",
        "instruction", "passage", "fact", "method", "reflect", "explore",
        "story_text", "page_text", "text", "content", "activity", "child_action",
    ):
        value = page.get(key)
        if isinstance(value, str) and value.strip():
            values.append(value.strip())
    for collection in ("questions", "puzzles", "panels"):
        items = page.get(collection)
        if isinstance(items, list):
            for item in items[:4]:
                if isinstance(item, dict):
                    for key in ("prompt", "visual", "instruction", "dialogue"):
                        value = item.get(key)
                        if isinstance(value, str) and value.strip():
                            values.append(value.strip())
    visual_model = page.get("visual_model")
    if isinstance(visual_model, dict):
        values.append("Visual learning model: " + json.dumps(visual_model, ensure_ascii=False))
    return " | ".join(values)[:1800]


def generate_page_artwork(
    plan_path: str | Path,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    max_images: int = 40,
    max_estimated_cost_usd: float = 2.0,
    style_reference: str | Path | None = None,
) -> Path:
    """Generate page-specific fal.ai artwork for a validated book plan.

    This function generates illustrations only. It never writes or edits book
    prose, questions, answers, page layouts or PDFs.
    """
    from brightsprout.book_types import BOOK_PROFILES, load_and_validate_book_plan

    key = api_key or os.environ.get("FAL_KEY")
    if not key:
        raise ImageGenerationError("Set FAL_KEY in the environment or GitHub Actions Secrets.")
    source = Path(plan_path).resolve()
    plan = load_and_validate_book_plan(source)
    category = plan["category"]
    profile = BOOK_PROFILES[category]
    selected = []
    for page in plan["pages"]:
        context = _page_art_context(page)
        required = bool(
            page.get("illustration_required")
            or page.get("scene_description")
            or page.get("illustration_brief")
            or page.get("visual_description")
            or page.get("artwork_brief")
            or page.get("illustration_prompt")
        )
        if profile["illustration"] in {"essential", "recommended"}:
            required = True
        if required:
            if not context:
                raise ImageGenerationError(
                    f"Page {page.get('page_id')} is marked for illustration but has no meaningful visual brief."
                )
            selected.append((page, context))
    if not selected:
        raise ImageGenerationError(
            f"No page-specific illustration briefs were found for category {category!r}."
        )
    if len(selected) > max_images:
        raise ImageGenerationError(
            f"Request needs {len(selected)} page illustrations, above the configured limit of {max_images}."
        )

    style_path = Path(style_reference).resolve() if style_reference else None
    if style_path and not style_path.is_file():
        raise ImageGenerationError(f"Style reference image does not exist: {style_path}")
    estimate = estimate_cost_usd(len(selected), 1 if style_path else 0)
    if estimate > max_estimated_cost_usd:
        raise ImageGenerationError(
            f"Estimated image cost is ${estimate:.2f}, above the configured cap of ${max_estimated_cost_usd:.2f}."
        )

    target = Path(output_dir).resolve()
    target.mkdir(parents=True, exist_ok=True)
    assets = []
    for page, context in selected:
        page_id = str(page.get("page_id", "")).strip()
        if not page_id or Path(page_id).name != page_id or page_id in {".", ".."}:
            raise ImageGenerationError(f"Unsafe or missing page_id: {page_id!r}")
        raw_path = target / f".{page_id}-raw.png"
        final_path = target / f"{page_id}.png"
        if category in {"educational", "early_learning", "puzzle", "stem_exploration"}:
            art_direction = (
                "Create a clear, playful educational illustration that teaches visually. "
                "Use concrete recognisable objects, accurate quantities and uncluttered staging. "
                "Never put written numbers, letters, labels, equations, answers or instructions in the image."
            )
        elif category in {"life_skills", "activity", "knowledge_reference"}:
            art_direction = (
                "Create an expressive, age-appropriate real-life learning scene with children "
                "actively doing something meaningful, a clear setting, readable body language "
                "and useful contextual objects. Avoid posed portraits."
            )
        elif category == "comic":
            art_direction = (
                "Create a dynamic comic-page illustration with clear sequential action, expressive "
                "characters and distinct visual beats. Do not include lettering, speech bubbles or text."
            )
        else:
            art_direction = (
                "Create an original, polished children's publishing illustration with expressive "
                "character acting, a specific environment, layered depth, varied composition and "
                "a strong focal point."
            )
        prompt = (
            "Original BrightSprout Publishing children's book artwork. "
            f"{art_direction} "
            "Beautiful, professional, cohesive, age-appropriate visual storytelling; "
            "clear silhouettes and details; carefully composed for an A5 portrait page; "
            "keep essential content away from trim edges. No text, watermark, logo, border "
            "or page number. Do not imitate any existing artist or copyrighted character. "
            f"BOOK TITLE: {plan['title']}. CATEGORY: {category}. "
            f"AGE RANGE: {plan['age_range']['min_age']}-{plan['age_range']['max_age']}. "
            f"PAGE: {page_id}. PAGE CONTENT CONTEXT: {context}. "
            "Use the supplied style reference for visual cohesion only; create a new original scene."
        )
        references = [style_path] if style_path else []
        raw_path.write_bytes(_request_image(prompt, key, references))
        _prepare_a5(raw_path, final_path)
        raw_path.unlink(missing_ok=True)
        assets.append(final_path.name)

    manifest = {
        "provider": "fal.ai",
        "model": MODEL,
        "output_dimensions": list(OUTPUT_SIZE),
        "final_dimensions": list(A5_PIXELS),
        "price_per_megapixel_usd": PRICE_PER_MEGAPIXEL_USD,
        "estimated_cost_usd": round(estimate, 4),
        "generated_image_count": len(assets),
        "page_artwork_count": len(assets),
        "category": category,
        "artwork_status": "generated_assets_pending_visual_review",
        "style_reference_used": bool(style_path),
        "assets": assets,
    }
    manifest_path = target / "generation-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path
