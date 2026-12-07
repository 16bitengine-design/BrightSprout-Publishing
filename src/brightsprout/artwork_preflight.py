"""Technical preflight for attached illustrations; artistic judgement stays human."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from PIL import Image

from brightsprout.book_types import BOOK_PROFILES


def inspect_plan_artwork(plan: dict[str, Any], plan_dir: str | Path) -> dict[str, Any]:
    root = Path(plan_dir).resolve()
    profile = BOOK_PROFILES[plan["category"]]
    if plan["category"] == "comic":
        required = [
            {
                **panel,
                "page_id": str(page.get("page_id", "unknown")),
                "panel_id": f"{page.get('page_id', 'unknown')}-panel-{panel.get('panel_number', index)}",
            }
            for page in plan["pages"]
            for index, panel in enumerate(page.get("panels", []), start=1)
        ]
    else:
        required = (
            list(plan["pages"])
            if profile["illustration"] in {"essential", "recommended"}
            else [
                page for page in plan["pages"]
                if page.get("illustration_required") or page.get("scene_description")
                or page.get("illustration_brief") or page.get("visual_description")
                or page.get("artwork_brief") or page.get("illustration_prompt")
            ]
        )
    seen: dict[str, str] = {}
    results = []
    blockers = []
    warnings = []
    for page in required:
        page_id = str(page.get("page_id", "unknown"))
        panel_id = page.get("panel_id")
        item_id = str(panel_id or page_id)
        value = page.get("illustration_path") or page.get("artwork_path")
        item: dict[str, Any] = {
            "page_id": page_id,
            "asset": value,
            "status": "blocked",
        }
        if panel_id:
            item["panel_id"] = str(panel_id)
        if not value:
            item["issue"] = "required illustration is missing"
            blockers.append(f"{item_id}: required illustration is missing")
            results.append(item)
            continue
        relative = Path(str(value))
        if relative.is_absolute() or ".." in relative.parts:
            item["issue"] = "asset path is unsafe"
            blockers.append(f"{item_id}: asset path is unsafe")
            results.append(item)
            continue
        asset = (root / relative).resolve()
        if root not in asset.parents or not asset.is_file():
            item["issue"] = "asset file is missing or outside the plan folder"
            blockers.append(f"{item_id}: asset file is missing or unsafe")
            results.append(item)
            continue
        try:
            digest = hashlib.sha256(asset.read_bytes()).hexdigest()
            if digest in seen:
                item["issue"] = f"duplicate of {seen[digest]}"
                blockers.append(f"{item_id}: duplicate illustration asset")
            else:
                seen[digest] = item_id
            with Image.open(asset) as image:
                image.verify()
            with Image.open(asset) as image:
                width, height = image.size
                item.update(width=width, height=height, format=image.format)
                if image.format not in {"PNG", "JPEG", "WEBP"}:
                    item["issue"] = "unsupported image format"
                    blockers.append(f"{item_id}: unsupported image format {image.format}")
                elif panel_id and (width < 1600 or height < 900):
                    item["issue"] = "comic panel resolution is too small"
                    blockers.append(f"{item_id}: comic panel resolution below 1600×900 pixels")
                elif panel_id and abs((width / height) - (16 / 9)) > 0.02:
                    item["issue"] = "comic panel aspect ratio must be 16:9"
                    blockers.append(f"{item_id}: comic panel aspect ratio is not 16:9")
                elif not panel_id and min(width, height) < 768:
                    item["issue"] = "image resolution is too small for print use"
                    blockers.append(f"{item_id}: image resolution below 768 pixels on its shortest side")
                else:
                    item["status"] = "technical_pass"
                    if not panel_id:
                        if height <= width:
                            item["warning"] = "portrait A5 pages normally need portrait artwork"
                            warnings.append(f"{item_id}: artwork is landscape or square")
                        if width < 1200 or height < 1600:
                            item["warning"] = "below preferred print-artwork pixel dimensions"
                            warnings.append(f"{item_id}: below preferred print-artwork pixel dimensions")
        except Exception as exc:
            item["issue"] = f"image cannot be decoded: {exc}"
            blockers.append(f"{item_id}: image cannot be decoded")
        results.append(item)
    return {
        "schema_version": 1,
        "check_type": "technical_illustration_preflight",
        "artistic_quality_assessed": False,
        "human_visual_review_required": True,
        "required_pages": len(required),
        "pages_passed": sum(item["status"] == "technical_pass" for item in results),
        "blockers": blockers,
        "warnings": warnings,
        "passed": not blockers,
        "pages": results,
    }
