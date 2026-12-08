"""Unit tests for image quality checks."""

from __future__ import annotations

import cv2
import numpy as np

from app.config import Settings
from app.services.quality import check_image_quality


def _make_textured_image(brightness: int = 130) -> np.ndarray:
    """Create a crisp synthetic checkerboard/textured image with controlled brightness."""
    rng = np.random.default_rng(42)
    base = np.full((480, 640, 3), brightness, dtype=np.int16)
    noise = rng.integers(-35, 36, size=(480, 640, 1))
    img = np.clip(base + noise, 0, 255).astype(np.uint8)
    cv2.rectangle(img, (80, 80), (260, 200), (20, 20, 20), 3)
    cv2.rectangle(img, (320, 120), (540, 340), (220, 220, 220), 3)
    return img


def test_quality_passes_on_crisp_well_lit_image() -> None:
    settings = Settings()
    img = _make_textured_image(130)
    res = check_image_quality(img, settings)
    assert res.passed is True
    assert res.reason_code is None


def test_quality_rejects_blurry_image() -> None:
    settings = Settings()
    img = _make_textured_image(130)
    blurred = cv2.GaussianBlur(img, (31, 31), 12.0)
    res = check_image_quality(blurred, settings)
    assert res.passed is False
    assert res.reason_code == "IMAGE_BLURRY"


def test_quality_rejects_too_dark_image() -> None:
    settings = Settings()
    img = _make_textured_image(25)
    res = check_image_quality(img, settings)
    assert res.passed is False
    assert res.reason_code == "TOO_DARK"


def test_quality_rejects_too_bright_image() -> None:
    settings = Settings()
    img = _make_textured_image(230)
    res = check_image_quality(img, settings)
    assert res.passed is False
    assert res.reason_code == "TOO_BRIGHT"


def test_quality_rejects_glare_image() -> None:
    settings = Settings()
    img = _make_textured_image(125)
    # Create > 2% saturated white pixels (>250) while keeping mean brightness <= 200
    img[20:160, 20:220] = 255
    res = check_image_quality(img, settings)
    assert res.passed is False
    assert res.reason_code == "GLARE"
