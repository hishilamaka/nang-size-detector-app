"""Image quality checks: blur, brightness, and glare detection."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from app.config import Settings
from app.schemas import RetakeReasonCode


@dataclass(frozen=True)
class QualityResult:
    """Outcome of image quality checks."""

    blur_score: float
    brightness: float
    glare_pct: float
    passed: bool
    reason_code: RetakeReasonCode | None = None
    message: str = ""


def check_image_quality(bgr: np.ndarray, settings: Settings) -> QualityResult:
    """Evaluate blur, brightness, and glare on a BGR image against configured thresholds."""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    glare_fraction = float(np.mean(gray > settings.glare_pixel_threshold))
    glare_pct = round(glare_fraction * 100.0, 2)

    if blur_score < settings.blur_min_laplacian_var:
        return QualityResult(
            blur_score=round(blur_score, 2),
            brightness=round(brightness, 2),
            glare_pct=glare_pct,
            passed=False,
            reason_code="IMAGE_BLURRY",
            message="The photo is blurry. Hold the phone steady above your hand and retake.",
        )

    if brightness < settings.brightness_min:
        return QualityResult(
            blur_score=round(blur_score, 2),
            brightness=round(brightness, 2),
            glare_pct=glare_pct,
            passed=False,
            reason_code="TOO_DARK",
            message="The photo is too dark. Move to a brighter area and retake.",
        )

    if brightness > settings.brightness_max:
        return QualityResult(
            blur_score=round(blur_score, 2),
            brightness=round(brightness, 2),
            glare_pct=glare_pct,
            passed=False,
            reason_code="TOO_BRIGHT",
            message="The photo is overexposed. Reduce direct light or flash and retake.",
        )

    if glare_fraction > settings.glare_max_fraction:
        return QualityResult(
            blur_score=round(blur_score, 2),
            brightness=round(brightness, 2),
            glare_pct=glare_pct,
            passed=False,
            reason_code="GLARE",
            message="There is glare on the note or nails. Turn off flash, avoid direct reflections, and retake.",
        )

    return QualityResult(
        blur_score=round(blur_score, 2),
        brightness=round(brightness, 2),
        glare_pct=glare_pct,
        passed=True,
    )
