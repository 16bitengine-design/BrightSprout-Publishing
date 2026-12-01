"""Configurable fal.ai artwork generation for paired BrightSprout editions.

The exact model endpoint and model-specific input fields are configured at runtime.
No credentials or model IDs are stored in source control.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from brightsprout.illustration_briefs import create_illustration_briefs


class FalGenerationError(RuntimeError):
    """Raised when fal.ai cannot produce or return a usable image."""


def _render_template(value: Any, replacements: dict[str, str]) -> Any:
    if isinstance(value, str):
        for key, replacement in replacements.items():
            value = value.replace("{" + key + "}", replacement)
        return value
    if isinstance(value, list):
        return [_render_template(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: _render_template(item, replacements) for key, item in value.items()}
    return value


def _load_arguments(variable: str, default: dict[str, Any]) -> dict[str, Any]:
    raw = os.getenv(variable)
    if not raw:
        return default
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise FalGenerationError(f"{variable} must contain valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise FalGenerationError(f"{variable} must be a JSON object")
    return value


def _find_image_url(value: Any) -> str | None:
    """Find the first returned image URL across common fal response shapes."""
    if isinstance(value, dict):
        for key in ("url", "image_url"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.startswith(("https://", "http://")):
                return candidate
        for child in value.values():
            found = _find_image_url(child)
            if found:
                return found
    elif isinstance(value, list):
        for child in value:
            found = _find_image_url(child)
            if found:
                return found
    return None


def _download_image(url: str, target: Path) -> None:
    request = Request(url, headers={"User-Agent": "BrightSprout-Publishing/1.0"})
    try:
        with urlopen(request, timeout=180) as response:
            payload = response.read()
    except Exception as exc:
        raise FalGenerationError(f"Could not download fal.ai image: {exc}") from exc
    if not payload:
        raise FalGenerationError("fal.ai returned an empty image")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)


def _generate(
    fal_client: Any,
    model_id: str,
    prompt: str,
    template: dict[str, Any],
    target: Path,
    reference_image_url: str | None = None,
) -> None:
    replacements = {"prompt": prompt, "negative_prompt": (
        "low resolution, blurry, malformed anatomy, extra limbs, duplicate characters, "
        "text, letters, watermark, logo, frame, cropped subject"
    )}
    if reference_image_url:
        replacements["reference_image_url"] = reference_image_url
    arguments = _render_template(template, replacements)
    try:
        result = fal_client.subscribe(model_id, arguments=arguments)
    except Exception as exc:
        raise FalGenerationError(f"fal.ai generation failed for {model_id}: {exc}") from exc
    image_url = _find_image_url(result)
    if not image_url:
        raise FalGenerationError(
            f"fal.ai response for {model_id} contained no image URL; inspect model output schema"
        )
    _download_image(image_url, target)


def generate_book_art(
    plan_path: str | Path,
    output_dir: str | Path,
    model_id: str | None = None,
) -> Path:
    """Generate full-colour pages and reference-conditioned coloring art via fal.ai.

    FAL_COLOR_ARGUMENTS_JSON and FAL_LINE_ARGUMENTS_JSON allow each model's input
    schema to be mapped without changing Python code. The line template must include
    the {reference_image_url} placeholder in a model-supported image input field.
    """
    endpoint = (model_id or os.getenv("FAL_MODEL_ID", "")).strip()
    api_key = os.getenv("FAL_KEY", "").strip()
    if not endpoint:
        raise FalGenerationError("Set FAL_MODEL_ID to your fal.ai model endpoint")
    if not api_key:
        raise FalGenerationError("Set FAL_KEY in the environment or GitHub Actions Secrets")

    try:
        import fal_client
    except ImportError as exc:
        raise FalGenerationError(
            "Install the optional fal.ai dependency with: pip install 'brightsprout-publishing[fal]'"
        ) from exc

    source = Path(plan_path).resolve()
    plan = json.loads(source.read_text(encoding="utf-8"))
    pages = plan.get("pages")
    if not isinstance(pages, list) or len(pages) < 36:
        raise FalGenerationError("A book plan must contain at least 36 pages")
    if not plan.get("book_id") or not plan.get("title"):
        raise FalGenerationError("Book plan requires book_id and title")

    colour_template = _load_arguments("FAL_COLOR_ARGUMENTS_JSON", {"prompt": "{prompt}"})
    line_template = _load_arguments("FAL_LINE_ARGUMENTS_JSON", {"prompt": "{prompt}"})
    serialized_line_template = json.dumps(line_template)
    if "{reference_image_url}" not in serialized_line_template:
        raise FalGenerationError(
            "FAL_LINE_ARGUMENTS_JSON must map {reference_image_url} to the model's "
            "reference-image input field so coloring art can match the colour scene"
        )

    root_arg = Path(output_dir)
    root = root_arg.resolve() if root_arg.is_absolute() else (source.parent / root_arg).resolve()
    assets = root / "assets"
    brief_path = root / "illustration-briefs.json"
    brief_path.parent.mkdir(parents=True, exist_ok=True)
    create_illustration_briefs(source, brief_path)
    briefs = json.loads(brief_path.read_text(encoding="utf-8"))["pages"]
    if len(briefs) != len(pages):
        raise FalGenerationError("Illustration brief count does not match story plan")

    generated_pages = []
    for page, brief in zip(pages, briefs, strict=True):
        page_id = page["page_id"]
        safe_id = re.sub(r"[^a-zA-Z0-9_-]", "-", page_id)
        colour_path = assets / f"{safe_id}-solution.png"
        line_path = assets / f"{safe_id}-original.png"

        _generate(fal_client, endpoint, brief["solution_art_prompt"], colour_template, colour_path)
        try:
            reference_url = fal_client.upload_file(str(colour_path))
        except Exception as exc:
            raise FalGenerationError(f"Could not upload colour reference for {page_id}: {exc}") from exc
        if not isinstance(reference_url, str) or not reference_url.startswith(("https://", "http://")):
            raise FalGenerationError(f"fal.ai upload did not return a usable URL for {page_id}")
        _generate(
            fal_client, endpoint, brief["original_art_prompt"], line_template,
            line_path, reference_url,
        )
        generated_pages.append({
            **page,
            "original_art": line_path.relative_to(root).as_posix(),
            "solution_art": colour_path.relative_to(root).as_posix(),
            "artwork_provenance": {
                "provider": "fal.ai",
                "model_id": endpoint,
                "generation_method": "colour scene followed by reference-conditioned line art",
            },
        })

    manifest = {
        "schema_version": 1,
        "book_id": plan["book_id"],
        "title": plan["title"],
        "book_type": plan.get("book_type", "standard_coloring_or_activity"),
        "story_beats": plan.get("story_beats", []),
        "pricing_ugx": plan.get("pricing_ugx", {}),
        "age_band": plan.get("age_band"),
        "characters": plan.get("characters", []),
        "pages": generated_pages,
        "artwork_status": "generated_pending_quality_validation",
        "artwork_provenance": {
            "provider": "fal.ai",
            "model_id": endpoint,
            "external_assets": [],
        },
    }
    manifest_path = root / f"{plan['book_id']}-generated-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path
