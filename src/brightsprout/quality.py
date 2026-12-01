"""Objective artwork preflight checks for BrightSprout illustrations.

These checks catch technical defects; they do not claim to judge artistic merit,
story suitability, anatomy, or semantic character consistency.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat

TARGET_SIZE = (1748, 2480)  # A5 at approximately 300 pixels per inch.
MINIMUM_SIZE = (1200, 1600)


def _image_metrics(path: Path, edition: str) -> dict[str, Any]:
    with Image.open(path) as opened:
        image = opened.convert("RGB")
    width, height = image.size
    pixels = width * height
    stats = ImageStat.Stat(image)
    grayscale = image.convert("L")
    histogram = grayscale.histogram()
    white_fraction = sum(histogram[245:]) / pixels
    dark_fraction = sum(histogram[:65]) / pixels
    midtone_fraction = sum(histogram[65:220]) / pixels

    rgb = image.load()
    step = max(1, int((pixels / 20000) ** 0.5))
    chromatic = 0
    sampled = 0
    for y in range(0, height, step):
        for x in range(0, width, step):
            r, g, b = rgb[x, y]
            if max(r, g, b) - min(r, g, b) > 16:
                chromatic += 1
            sampled += 1
    chroma_fraction = chromatic / max(1, sampled)

    issues: list[str] = []
    warnings: list[str] = []
    if width < MINIMUM_SIZE[0] or height < MINIMUM_SIZE[1]:
        issues.append(
            f"Resolution {width}x{height} is below minimum {MINIMUM_SIZE[0]}x{MINIMUM_SIZE[1]}"
        )
    elif width < TARGET_SIZE[0] or height < TARGET_SIZE[1]:
        warnings.append(
            f"Below preferred A5 300-DPI target {TARGET_SIZE[0]}x{TARGET_SIZE[1]}"
        )

    if edition == "original":
        if chroma_fraction > 0.002:
            issues.append("Color detected in black-and-white coloring artwork")
        if white_fraction < 0.45:
            issues.append("Background is not sufficiently white/open for coloring")
        if dark_fraction < 0.002:
            issues.append("Line art appears too faint or nearly blank")
        if dark_fraction > 0.30:
            warnings.append("Large dark area may reduce usable coloring space")
        if midtone_fraction > 0.28:
            warnings.append("Excessive grey shading may make the page difficult to color")
    else:
        if chroma_fraction < 0.005:
            issues.append("Solution artwork does not contain enough visible colour")

    return {
        "width": width,
        "height": height,
        "target_pixels": list(TARGET_SIZE),
        "white_fraction": round(white_fraction, 4),
        "dark_fraction": round(dark_fraction, 4),
        "midtone_fraction": round(midtone_fraction, 4),
        "sampled_chroma_fraction": round(chroma_fraction, 4),
        "issues": issues,
        "warnings": warnings,
    }


def inspect_manifest(manifest_path: str | Path) -> dict[str, Any]:
    source = Path(manifest_path).resolve()
    manifest = json.loads(source.read_text(encoding="utf-8"))
    page_results = []
    for page in manifest.get("pages", []):
        result = {"page_id": page.get("page_id")}
        for edition, key in (("original", "original_art"), ("solution", "solution_art")):
            asset = (source.parent / page.get(key, "")).resolve()
            try:
                result[edition] = _image_metrics(asset, edition)
            except Exception as exc:
                result[edition] = {
                    "issues": [f"Could not inspect artwork: {exc}"],
                    "warnings": [],
                }
        result["passed"] = not any(
            result[edition]["issues"] for edition in ("original", "solution")
        )
        page_results.append(result)

    failed = [page["page_id"] for page in page_results if not page["passed"]]
    warning_count = sum(
        len(page[edition]["warnings"])
        for page in page_results
        for edition in ("original", "solution")
    )
    return {
        "book_id": manifest.get("book_id"),
        "title": manifest.get("title"),
        "check_type": "technical_artwork_preflight",
        "artistic_quality_assessed": False,
        "pages_checked": len(page_results),
        "pages_passed": len(page_results) - len(failed),
        "pages_failed": len(failed),
        "warning_count": warning_count,
        "failed_page_ids": failed,
        "passed": bool(page_results) and not failed,
        "pages": page_results,
    }


def write_quality_report(manifest_path: str | Path, output_path: str | Path) -> dict[str, Any]:
    report = inspect_manifest(manifest_path)
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    return report
