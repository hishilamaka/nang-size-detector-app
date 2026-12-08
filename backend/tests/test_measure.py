"""Unit tests for nail segmentation, width measurement, calibration, and image I/O."""

from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image
import pytest

from app.config import Settings
from app.services.image_io import InvalidImageError, decode_and_normalize
from app.services.measure import CalibrationConfig, measure_mask_width_mm, measure_nail_width
from app.services.nail_segmenter import segment_nail


def test_decode_and_normalize_resizes_and_applies_exif() -> None:
    # Create a 4000x2000 RGB image and encode as JPEG with EXIF Orientation=6 (rotate 90 CW)
    pil = Image.new("RGB", (4000, 2000), color=(120, 150, 180))
    exif = pil.getexif()
    exif[274] = 6  # Orientation 6 -> rotated dimensions become 2000x4000
    buf = io.BytesIO()
    pil.save(buf, format="JPEG", exif=exif.tobytes())

    decoded = decode_and_normalize(buf.getvalue(), max_long_side_px=3000)
    h, w = decoded.bgr.shape[:2]
    assert max(h, w) == 3000
    assert h > w  # EXIF rotation turned landscape into portrait
    assert pytest.approx(decoded.scale_factor, rel=1e-3) == 0.75


def test_decode_rejects_non_image_bytes() -> None:
    with pytest.raises(InvalidImageError):
        decode_and_normalize(b"this is definitely not a jpeg")


def test_measure_mask_width_and_calibration_override() -> None:
    settings = Settings()
    px_per_mm = 10.0
    # Draw an oval nail mask with exact horizontal width of 102 px (10.2 mm)
    mask = np.zeros((300, 300), dtype=np.uint8)
    cv2.ellipse(mask, (150, 150), (51, 70), 0, 0, 360, 255, -1)

    raw_mm = measure_mask_width_mm(mask, px_per_mm=px_per_mm, percentile=95.0)
    assert 10.0 <= raw_mm <= 10.4

    from app.services.nail_segmenter import NailSegmentationResult

    seg = NailSegmentationResult(
        finger="index",
        crop_bgr=np.zeros((300, 300, 3), dtype=np.uint8),
        mask=mask,
        solidity=0.98,
        area_mm2=110.0,
        area_plausible=True,
        used_fallback=False,
        crop_center_roi_xy=(150.0, 150.0),
        crop_half_width_px=150,
    )
    cal = CalibrationConfig(
        slope=1.0,
        intercept=0.0,
        per_finger_overrides={"index": {"slope": 1.05, "intercept": -0.2}},
    )
    res = measure_nail_width(
        seg=seg,
        px_per_mm=px_per_mm,
        landmark_score=0.95,
        note_aspect_error_pct=0.5,
        note_tolerance_pct=5.0,
        calibration=cal,
        settings=settings,
    )
    expected = round(1.05 * res.raw_width_mm - 0.2, 2)
    assert res.width_mm == pytest.approx(expected, abs=0.05)
    assert res.needs_review is False
    assert res.confidence > 0.8


def test_segment_nail_on_synthetic_finger_crop() -> None:
    settings = Settings()
    px_per_mm = 10.0
    roi = np.full((600, 600, 3), 230, dtype=np.uint8)
    # Skin-toned finger body pointing up
    cv2.rectangle(roi, (220, 120), (380, 520), (140, 170, 210), -1)
    # Distinct lighter/pinkish nail plate ~10.0 mm wide (half-width 50 px)
    cv2.ellipse(roi, (300, 195), (50, 65), 0, 0, 360, (195, 200, 240), -1)

    tip_xy = np.array([300.0, 130.0], dtype=np.float32)
    dip_xy = np.array([300.0, 315.0], dtype=np.float32)
    seg = segment_nail(roi, "index", tip_xy, dip_xy, px_per_mm, settings)

    assert seg.area_mm2 > 20.0
    assert seg.solidity > 0.85
    measured_mm = measure_mask_width_mm(seg.mask, px_per_mm, 95.0)
    assert 8.0 <= measured_mm <= 12.0


def test_implausible_width_flags_needs_review() -> None:
    settings = Settings()
    from app.services.nail_segmenter import NailSegmentationResult

    tiny_mask = np.zeros((200, 200), dtype=np.uint8)
    tiny_mask[90:110, 95:115] = 255  # 2.0 mm wide at 10 px/mm (< 4.0 mm)
    seg = NailSegmentationResult(
        finger="little",
        crop_bgr=np.zeros((200, 200, 3), dtype=np.uint8),
        mask=tiny_mask,
        solidity=0.95,
        area_mm2=4.0,
        area_plausible=False,
        used_fallback=False,
        crop_center_roi_xy=(100.0, 100.0),
        crop_half_width_px=100,
    )
    res = measure_nail_width(
        seg=seg,
        px_per_mm=10.0,
        landmark_score=0.9,
        note_aspect_error_pct=0.0,
        note_tolerance_pct=5.0,
        calibration=CalibrationConfig(1.0, 0.0, {}),
        settings=settings,
    )
    assert res.needs_review is True
