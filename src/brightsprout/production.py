"""Manifest validation, artwork quality gates and paired A5 PDF production."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

A5 = (148 * 72 / 25.4, 210 * 72 / 25.4)
REQUIRED_STORY_BEATS = {
    "beginning_and_setting",
    "introduction_of_main_characters",
    "important_events_and_decisions",
    "climax_or_turning_point",
    "resolution_and_ending",
}
STANDARD_PRICES_UGX = {"original": 8000, "solution": 10000}


class ProductionError(ValueError):
    """Raised when a book manifest or its assets fail production checks."""


def _is_colour(image: Image.Image) -> bool:
    """Detect actual per-pixel chroma, not merely unequal average channel brightness."""
    red, green, blue = image.convert("RGB").split()
    differing = ImageChops.difference(red, green).point(lambda value: 255 if value > 12 else 0)
    differing = ImageChops.lighter(
        differing,
        ImageChops.difference(green, blue).point(lambda value: 255 if value > 12 else 0),
    )
    histogram = differing.histogram()
    chromatic_pixels = histogram[255]
    return chromatic_pixels / max(1, image.width * image.height) > 0.005

