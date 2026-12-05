"""Paid Google Gemini image backend for print-oriented storybook artwork.

Uses the Gemini API paid tier only. It never silently falls back to procedural art.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

MODEL = "gemini-3.1-flash-image"
IMAGE_COST_USD = {"1K": 0.067, "2K": 0.101, "4K": 0.151}
A5_PIXELS = (1748, 2480)


class ImageGenerationError(RuntimeError):
    """Raised when Gemini cannot produce a valid print asset."""


def _request_image(prompt: str, api_key: str, size: str, references: list[Path] | None = None) -> bytes:
    parts: list[dict[str, Any]] = [{"text": prompt}]
    for path in references or []:
        with Image.open(path) as image:
            image.verify()
        raw = path.read_bytes()
        mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
        parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(raw).decode("ascii")}})
    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "3:4", "imageSize": size},
        },
    }
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                data = json.loads(response.read().decode("utf-8"))
            for candidate in data.get("candidates", []):
                for part in candidate.get("content", {}).get("parts", []):
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        return base64.b64decode(inline["data"])
            raise ImageGenerationError("Gemini returned no image data for this prompt.")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1200]
            if exc.code in {429, 500, 502, 503, 504} and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise ImageGenerationError(f"Gemini API returned HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise ImageGenerationError(f"Gemini API request failed: {exc}") from exc
    raise ImageGenerationError("Gemini image request failed after retries.")


def _prepare_a5(source: Path, destination: Path) -> None:
    """Crop to the A5 portrait ratio and resample to the exact 300-DPI pixel canvas."""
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
        image = image.resize(A5_PIXELS, Image.Resampling.LANCZOS)
        image.save(destination, format="PNG", dpi=(300, 300), optimize=True)


def generate_storybook_artwork(
    brief_path: str | Path,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    image_size: str = "4K",
    max_images: int = 40,
    max_estimated_cost_usd: float = 10.0,
    style_reference: str | Path | None = None,
) -> Path:
    """Generate character sheets first, then page art conditioned on those sheets."""
    key = api_key or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise ImageGenerationError("Set GEMINI_API_KEY in the environment or GitHub Actions Secrets.")
    size = image_size.upper()
    if size not in IMAGE_COST_USD:
        raise ImageGenerationError(f"Unsupported image size {image_size!r}; choose 1K, 2K or 4K.")
    source = Path(brief_path)
    try:
        brief = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ImageGenerationError(f"Could not read illustration brief: {exc}") from exc
    pages = brief.get("pages")
    sheets = brief.get("character_reference_sheets", [])
    if not isinstance(pages, list) or not pages:
        raise ImageGenerationError("Illustration brief contains no page prompts.")
    count = len(pages) + len(sheets)
    if count > max_images:
        raise ImageGenerationError(f"Request needs {count} images, above the configured limit of {max_images}.")
    estimate = count * IMAGE_COST_USD[size]
    if estimate > max_estimated_cost_usd:
        raise ImageGenerationError(
            f"Estimated image cost is ${estimate:.2f}, above the configured cap of ${max_estimated_cost_usd:.2f}."
        )

    target = Path(output_dir)
    target.mkdir(parents=True, exist_ok=True)
    references: list[Path] = []
    if style_reference:
        reference = Path(style_reference)
        if not reference.is_file():
            raise ImageGenerationError(f"Style reference image does not exist: {reference}")
        references.append(reference)

    for sheet in sheets:
        name = str(sheet.get("character_id") or sheet.get("name") or f"character-{len(references)+1}")
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "-" for ch in name).strip("-")
        raw_path = target / f".{safe}-reference-raw.png"
        final_path = target / f"{safe}-reference.png"
        prompt = (
            "Create an original premium children's picture-book character model sheet. "
            "Show the same character in front, side and three-quarter views, plus distinct "
            "expressions and active full-body poses. Refined natural anatomy, expressive face, "
            "appealing silhouette, rich painterly storybook finish, clear details and cohesive "
            "colour palette. Plain light neutral background, no lettering, labels, watermark "
            f"or border. Character brief: {sheet.get('prompt', '')}"
        )
        raw_path.write_bytes(_request_image(prompt, key, size, references))
        _prepare_a5(raw_path, final_path)
        raw_path.unlink(missing_ok=True)
        references.append(final_path)

    for page in pages:
        page_id = str(page.get("page_id", "")).strip()
        if not page_id or Path(page_id).name != page_id or page_id in {".", ".."}:
            raise ImageGenerationError(f"Unsafe or missing page_id: {page_id!r}")
        raw_path = target / f".{page_id}-raw.png"
        final_path = target / f"{page_id}.png"
        prompt = (
            "Create a single original, premium-quality children's storybook interior illustration. "
            "Portrait composition, immersive story-specific environment, expressive character acting, "
            "believable child-friendly anatomy, distinctive faces, layered depth, natural lighting, "
            "beautiful colour harmony, carefully composed focal point, rich environmental details, "
            "and professional picture-book finish. Make the scene visually engaging and emotionally "
            "clear. Vary camera angle, distance, staging and pose from other pages. Keep the main "
            "action away from trim edges and leave the requested quiet text-safe area. No text, "
            "captions, lettering, logo, watermark, border or page number. Do not imitate any existing "
            "artist, book illustration or copyrighted character. "
            f"BOOK: {brief.get('title', '')}. PAGE: {page.get('page_number', '')}. "
            f"SCENE: {page.get('scene_description', '')}. "
            f"TEXT SAFE AREA: {page.get('text_safe_area', 'as composition allows')}. "
            f"ART DIRECTION: {page.get('prompt', '')}"
        )
        raw_path.write_bytes(_request_image(prompt, key, size, references))
        _prepare_a5(raw_path, final_path)
        raw_path.unlink(missing_ok=True)

    manifest = {
        "provider": "Google Gemini API",
        "model": MODEL,
        "image_size": size,
        "estimated_cost_usd": round(estimate, 3),
        "generated_image_count": count,
        "page_artwork_count": len(pages),
        "character_reference_count": len(sheets),
        "artwork_status": "generated_assets_pending_visual_review",
        "style_reference_used": bool(style_reference),
        "assets": [f"{page['page_id']}.png" for page in pages],
    }
    (target / "generation-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return target / "generation-manifest.json"
