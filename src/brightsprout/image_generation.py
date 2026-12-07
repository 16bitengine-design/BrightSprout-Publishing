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

from PIL import Image, ImageChops, ImageOps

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


def _request_image(\n    prompt: str, api_key: str, references: list[Path] | None = None,\n    image_size: tuple[int, int] | None = None,\n) -> bytes:
    refs = references or []
    if len(refs) > 4:
        raise ImageGenerationError("FLUX.2 Flash supports at most four reference images per request.")
    payload = {
        "prompt": prompt,
        "image_size": {"width": (image_size or OUTPUT_SIZE)[0], "height": (image_size or OUTPUT_SIZE)[1]},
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



def _prepare_comic_panel(source: Path, destination: Path) -> None:
    """Export a landscape comic panel at 300 DPI with a 16:9 composition."""
    with Image.open(source) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
        target_ratio = 16 / 9
        width, height = image.size
        if width / height > target_ratio:
            new_width = round(height * target_ratio)
            left = (width - new_width) // 2
            image = image.crop((left, 0, left + new_width, height))
        else:
            new_height = round(width / target_ratio)
            top = (height - new_height) // 2
            image = image.crop((0, top, width, top + new_height))
        image.resize((2480, 1395), Image.Resampling.LANCZOS).save(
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



def _generate_comic_panel_artwork(
    plan: dict,
    target: Path,
    api_key: str,
    *,
    max_images: int,
    max_estimated_cost_usd: float,
    style_reference: str | Path | None,
) -> Path:
    """Generate a distinct illustration for every comic panel, never one image per page."""
    panels = [
        (page, index, panel)
        for page in plan["pages"]
        for index, panel in enumerate(page.get("panels", []), start=1)
    ]
    if not panels:
        raise ImageGenerationError("Comic plan contains no panels to illustrate.")
    if len(panels) > max_images:
        raise ImageGenerationError(
            f"Request needs {len(panels)} panel illustrations, above the configured limit of {max_images}."
        )
    style_path = Path(style_reference).resolve() if style_reference else None
    if style_path and not style_path.is_file():
        raise ImageGenerationError(f"Style reference image does not exist: {style_path}")
    estimate = estimate_cost_usd(len(panels), 1 if style_path else 0)
    if estimate > max_estimated_cost_usd:
        raise ImageGenerationError(
            f"Estimated image cost is ${estimate:.2f}, above the configured cap of ${max_estimated_cost_usd:.2f}."
        )
    target.mkdir(parents=True, exist_ok=True)
    assets = []
    for page, index, panel in panels:
        page_id = str(page.get("page_id", "")).strip()
        if not page_id or Path(page_id).name != page_id or page_id in {".", ".."}:
            raise ImageGenerationError(f"Unsafe or missing page_id: {page_id!r}")
        panel_number = panel.get("panel_number", index)
        if not isinstance(panel_number, int) or isinstance(panel_number, bool) or panel_number < 1:
            raise ImageGenerationError(f"{page_id}: panel_number must be a positive integer.")
        filename = f"{page_id}-panel-{panel_number}.png"
        raw_path, final_path = target / f".{page_id}-panel-{panel_number}-raw.png", target / filename
        context = " | ".join(
            str(panel.get(key, "")).strip()
            for key in ("visual", "acting", "character", "dialogue", "setting", "camera")
            if isinstance(panel.get(key), str) and panel.get(key, "").strip()
        )
        if not context:
            raise ImageGenerationError(f"{page_id} panel {panel_number} has no meaningful visual brief.")
        prompt = (
            "Create one original, polished children's comic panel illustration. "
            "Show exactly this panel's single sequential story beat, with expressive character acting, "
            "clear staging, a specific environment and a readable focal action. Preserve character "
            "appearance and clothing consistently across the comic. Compose as a landscape comic panel, "
            "not a full page or a multi-panel grid. No lettering, speech bubbles, captions, text, "
            "watermarks, borders or page numbers. Do not imitate existing artists or copyrighted characters. "
            f"BOOK: {plan['title']}. PAGE: {page_id}. PANEL: {panel_number}. "
            f"AGE RANGE: {plan['age_range']['min_age']}-{plan['age_range']['max_age']}. "
            f"PANEL BRIEF: {context}"
        )
        raw_path.write_bytes(_request_image(prompt, api_key, [style_path] if style_path else [], image_size=(2048, 1152)))
        _prepare_comic_panel(raw_path, final_path)
        raw_path.unlink(missing_ok=True)
        assets.append({"page_id": page_id, "panel_number": panel_number, "asset": filename})
    manifest = {
        "provider": "fal.ai", "model": MODEL, "output_dimensions": list(OUTPUT_SIZE),
        "final_dimensions": list(A5_PIXELS), "price_per_megapixel_usd": PRICE_PER_MEGAPIXEL_USD,
        "estimated_cost_usd": round(estimate, 4), "generated_image_count": len(assets),
        "panel_artwork_count": len(assets), "category": "comic",
        "artwork_status": "generated_assets_pending_visual_review",
        "style_reference_used": bool(style_path), "assets": assets,
    }
    manifest_path = target / "generation-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path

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
    if category == "comic":
        return _generate_comic_panel_artwork(
            plan, Path(output_dir).resolve(), key, max_images=max_images,
            max_estimated_cost_usd=max_estimated_cost_usd,
            style_reference=style_reference,
        )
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


def _validate_colouring_line_art(path: Path) -> dict:
    """Reject colour, grey shading and dark/filled backgrounds in colouring art."""
    with Image.open(path) as opened:
        image = opened.convert("RGB")
        gray = image.convert("L")
        pixels = list(gray.resize((240, 340), Image.Resampling.LANCZOS).getdata())
        total = len(pixels)
        near_white = sum(value >= 245 for value in pixels) / total
        dark_ink = sum(value <= 90 for value in pixels) / total
        mid_gray = sum(91 <= value < 245 for value in pixels) / total
        channels = image.resize((120, 170), Image.Resampling.LANCZOS).split()
        chroma = max(
            Image.eval(ImageChops.difference(channels[0], channels[1]), lambda value: value).getextrema()[1],
            Image.eval(ImageChops.difference(channels[1], channels[2]), lambda value: value).getextrema()[1],
            Image.eval(ImageChops.difference(channels[0], channels[2]), lambda value: value).getextrema()[1],
        )
    if chroma > 8:
        raise ImageGenerationError(f"{path.name} is not monochrome line art.")
    if near_white < 0.55 or dark_ink > 0.30 or mid_gray > 0.35:
        raise ImageGenerationError(
            f"{path.name} failed clean-page checks (white={near_white:.1%}, "
            f"ink={dark_ink:.1%}, grey={mid_gray:.1%}); regenerate rather than publish."
        )
    return {
        "near_white_pixel_ratio": round(near_white, 4),
        "dark_ink_pixel_ratio": round(dark_ink, 4),
        "mid_gray_pixel_ratio": round(mid_gray, 4),
        "chroma_max": chroma,
    }


def generate_colouring_artwork(
    plan_path: str | Path,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    max_pages: int = 36,
    max_estimated_cost_usd: float = 2.0,
    style_reference: str | Path | None = None,
) -> Path:
    """Generate paired black-line colouring pages and composition-matched colour references.

    fal.ai is used only for illustrations. Every colour reference is edited from
    its corresponding line-art page so the two editions share the same scene.
    Technical image checks are fail-closed; artistic review remains separate.
    """
    from brightsprout.book_types import load_and_validate_book_plan

    key = api_key or os.environ.get("FAL_KEY")
    if not key:
        raise ImageGenerationError("Set FAL_KEY in the environment or GitHub Actions Secrets.")
    source = Path(plan_path).resolve()
    plan = load_and_validate_book_plan(source)
    if plan["category"] != "colouring":
        raise ImageGenerationError("generate_colouring_artwork requires a plan with category='colouring'.")
    selected = []
    for page in plan["pages"]:
        context = _page_art_context(page)
        if not context:
            raise ImageGenerationError(
                f"Colouring page {page.get('page_id')} needs a specific scene description or illustration brief."
            )
        selected.append((page, context))
    if len(selected) > max_pages:
        raise ImageGenerationError(
            f"Request needs {len(selected)} paired pages, above the configured limit of {max_pages}."
        )
    style_path = Path(style_reference).resolve() if style_reference else None
    if style_path and not style_path.is_file():
        raise ImageGenerationError(f"Style reference image does not exist: {style_path}")
    # Each page costs one line-art generation and one colour-reference edit.
    estimate = estimate_cost_usd(len(selected) * 2, 1)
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
        raw_line = target / f".{page_id}-line-raw.png"
        line_path = target / f"{page_id}-line.png"
        raw_colour = target / f".{page_id}-colour-raw.png"
        colour_path = target / f"{page_id}-colour.png"
        line_prompt = (
            "Create a professional children's colouring-book illustration as pure black ink line art. "
            "White paper background (#FFFFFF), crisp clean black outlines only, closed and clearly "
            "separated contours, generous open spaces for crayons, smooth confident varied line weight, "
            "recognisable expressive characters and a complete but uncluttered scene. No colour, no grey, "
            "no gradients, no shadows, no hatching, no cross-hatching, no texture, no filled black areas, "
            "no text, letters, numbers, watermark, border or page number. Keep all important objects "
            "inside safe margins. The illustration must be easy to colour and suitable for children aged "
            f"{plan['age_range']['min_age']}-{plan['age_range']['max_age']}. "
            f"BOOK: {plan['title']}. SCENE: {context}. Create original artwork, not an imitation."
        )
        references = [style_path] if style_path else []
        raw_line.write_bytes(_request_image(line_prompt, key, references))
        _prepare_a5(raw_line, line_path)
        raw_line.unlink(missing_ok=True)
        line_metrics = _validate_colouring_line_art(line_path)
        colour_prompt = (
            "Colour this exact children's colouring-book illustration. Preserve every character, "
            "object, outline, pose, proportion, position and background detail exactly; do not add, "
            "remove, crop, rearrange or redesign anything. Apply attractive, age-appropriate, natural "
            "storybook colours with neat flat fills inside the existing outlines, gentle tonal depth, "
            "and a harmonious palette. No text, lettering, watermark or border."
        )
        raw_colour.write_bytes(_request_image(colour_prompt, key, [line_path]))
        _prepare_a5(raw_colour, colour_path)
        raw_colour.unlink(missing_ok=True)
        assets.append({
            "page_id": page_id,
            "line_art": line_path.name,
            "colour_reference": colour_path.name,
            "line_art_checks": line_metrics,
        })
    manifest = {
        "provider": "fal.ai",
        "model": MODEL,
        "edit_model": EDIT_MODEL,
        "category": "colouring",
        "output_dimensions": list(OUTPUT_SIZE),
        "final_dimensions": list(A5_PIXELS),
        "price_per_megapixel_usd": PRICE_PER_MEGAPIXEL_USD,
        "estimated_cost_usd": round(estimate, 4),
        "paired_page_count": len(assets),
        "generated_image_count": len(assets) * 2,
        "artwork_status": "technical_checks_passed_pending_visual_editorial_review",
        "artistic_quality_assessed": False,
        "style_reference_used": bool(style_path),
        "assets": assets,
    }
    manifest_path = target / "colouring-generation-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path



def generate_cover_artwork(
    plan_path: str | Path,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    max_estimated_cost_usd: float = 0.05,
) -> Path:
    """Generate one original, text-free front-cover illustration for a real book plan."""
    from brightsprout.book_types import load_and_validate_book_plan

    key = api_key or os.environ.get("FAL_KEY")
    if not key:
        raise ImageGenerationError("Set FAL_KEY in the environment or GitHub Actions Secrets.")
    source = Path(plan_path).resolve()
    plan = load_and_validate_book_plan(source)
    estimate = estimate_cost_usd(1, 0)
    if estimate > max_estimated_cost_usd:
        raise ImageGenerationError(
            f"Estimated cover-art cost is ${estimate:.3f}, above the configured cap of ${max_estimated_cost_usd:.2f}."
        )
    age = plan["age_range"]
    characters = plan.get("characters", [])
    character_context = "; ".join(
        f"{item.get('name', 'character')}: {item.get('species', 'original character')}, "
        f"{item.get('visual_identity', item.get('personality', ''))}"
        for item in characters if isinstance(item, dict)
    )
    scene_context = plan.get("cover_illustration_brief") or plan.get("setting") or ""
    if not scene_context:
        first_page = plan["pages"][0]
        scene_context = first_page.get("scene_description") or first_page.get("illustration_brief") or ""
    prompt = (
        "Create one exceptional, original front-cover illustration for a professionally published "
        "children's book. The artwork must be a single finished illustration, not a book mockup. "
        "Portrait A5 composition, strong readable focal point, expressive characters with clear action, "
        "beautiful layered environment, thoughtful foreground/midground/background, polished 2D storybook "
        "illustration, appealing colour harmony, rich but controlled detail, clean silhouettes and excellent "
        "visual storytelling. Make the characters visibly interact with the setting or each other; avoid "
        "static character line-ups. Leave a calm uncluttered area near the upper portion for the publisher "
        "to add the title later. Do not render any text, letters, numbers, logos, watermarks, borders or "
        "typography. Do not imitate any existing artist, book cover, franchise or copyrighted character. "
        f"BOOK TITLE CONTEXT: {plan['title']}. CATEGORY: {plan['category']}. "
        f"TARGET AGE: {age['min_age']}-{age['max_age']}. SETTING: {plan.get('setting', '')}. "
        f"CHARACTER DESIGN CONTEXT: {character_context}. SCENE DIRECTION: {scene_context}. "
        "The result must be original, warm, playful and commercially polished for children."
    )
    target = Path(output_dir).resolve()
    target.mkdir(parents=True, exist_ok=True)
    raw_path = target / ".cover-artwork-raw.png"
    final_path = target / "cover-artwork.png"
    raw_path.write_bytes(_request_image(prompt, key))
    _prepare_a5(raw_path, final_path)
    raw_path.unlink(missing_ok=True)
    manifest = {
        "schema_version": 1,
        "provider": "fal.ai",
        "model": MODEL,
        "category": plan["category"],
        "book_id": plan["book_id"],
        "title": plan["title"],
        "output_dimensions": list(OUTPUT_SIZE),
        "final_dimensions": list(A5_PIXELS),
        "estimated_cost_usd": round(estimate, 4),
        "artwork_status": "generated_pending_visual_editorial_review",
        "text_rendered": False,
        "artistic_quality_assessed": False,
        "asset": final_path.name,
    }
    manifest_path = target / "cover-artwork-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return final_path
