"""Nail width measurement, calibration correction, and confidence scoring."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.config import Settings, load_json_data
from app.schemas import FingerName
from app.services.nail_segmenter import NailSegmentationResult


@dataclass(frozen=True)
class CalibrationConfig:
    """Linear calibration parameters loaded from calibration.json."""

    slope: float
    intercept: float
    per_finger_overrides: dict[str, dict[str, float]]


@dataclass(frozen=True)
class NailWidthMeasurement:
    """Measured raw and calibrated width in mm plus confidence metadata."""

    finger: FingerName
    raw_width_mm: float
    width_mm: float
    confidence: float
    needs_review: bool


def load_calibration(settings: Settings) -> CalibrationConfig:
    """Load calibration correction parameters from calibration.json."""
    raw = load_json_data(settings.calibration_path)
    return CalibrationConfig(
        slope=float(raw.get("slope", 1.0)),
        intercept=float(raw.get("intercept", 0.0)),
        per_finger_overrides=dict(raw.get("per_finger_overrides", {})),
    )


def measure_mask_width_mm(
    mask: np.ndarray,
    px_per_mm: float,
    percentile: float = 95.0,
) -> float:
    """Compute nail width in mm from the given percentile of foreground mask row widths."""
    if mask.size == 0 or px_per_mm <= 0:
        return 0.0

    row_counts = np.count_nonzero(mask > 0, axis=1)
    active_rows = row_counts[row_counts > 0]
    if active_rows.size == 0:
        return 0.0

    width_px = float(np.percentile(active_rows, percentile))
    return width_px / px_per_mm


def apply_calibration(
    raw_width_mm: float,
    finger: FingerName,
    calibration: CalibrationConfig,
) -> float:
    """Apply linear calibration correction (with optional per-finger override)."""
    override = calibration.per_finger_overrides.get(finger)
    if override:
        slope = float(override.get("slope", calibration.slope))
        intercept = float(override.get("intercept", calibration.intercept))
    else:
        slope = calibration.slope
        intercept = calibration.intercept
    return slope * raw_width_mm + intercept


def compute_confidence(
    solidity: float,
    area_plausible: bool,
    width_plausible: bool,
    landmark_score: float,
    note_aspect_error_pct: float,
    note_tolerance_pct: float,
    used_fallback: bool,
) -> float:
    """Combine segmentation, landmark, and scale diagnostics into a 0-1 confidence score."""
    solidity_score = max(0.0, min(1.0, solidity))
    area_score = 1.0 if area_plausible else 0.35
    width_score = 1.0 if width_plausible else 0.2
    lm_score = max(0.0, min(1.0, landmark_score))
    tol = max(note_tolerance_pct, 0.1)
    note_score = max(0.0, min(1.0, 1.0 - (note_aspect_error_pct / tol) * 0.5))

    combined = (
        0.35 * solidity_score
        + 0.20 * area_score
        + 0.20 * width_score
        + 0.15 * lm_score
        + 0.10 * note_score
    )
    if used_fallback:
        combined *= 0.9
    return round(max(0.0, min(1.0, combined)), 2)


def measure_nail_width(
    seg: NailSegmentationResult,
    px_per_mm: float,
    landmark_score: float,
    note_aspect_error_pct: float,
    note_tolerance_pct: float,
    calibration: CalibrationConfig,
    settings: Settings,
) -> NailWidthMeasurement:
    """Measure a segmented nail, apply calibration, and assess confidence."""
    raw_width = measure_mask_width_mm(seg.mask, px_per_mm, settings.nail_width_percentile)
    corrected = apply_calibration(raw_width, seg.finger, calibration)

    width_plausible = (
        settings.nail_min_width_mm <= corrected <= settings.nail_max_width_mm
    )
    confidence = compute_confidence(
        solidity=seg.solidity,
        area_plausible=seg.area_plausible,
        width_plausible=width_plausible,
        landmark_score=landmark_score,
        note_aspect_error_pct=note_aspect_error_pct,
        note_tolerance_pct=note_tolerance_pct,
        used_fallback=seg.used_fallback,
    )

    needs_review = (
        not width_plausible
        or not seg.area_plausible
        or seg.solidity < settings.nail_min_solidity
        or confidence < settings.min_confidence_threshold
    )

    return NailWidthMeasurement(
        finger=seg.finger,
        raw_width_mm=round(raw_width, 2),
        width_mm=round(corrected, 2),
        confidence=confidence,
        needs_review=needs_review,
    )
