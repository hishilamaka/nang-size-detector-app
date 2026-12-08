"""Unit tests for synthetic reference note detection and perspective scale accuracy."""

from __future__ import annotations

import cv2
import numpy as np

from app.config import Settings
from app.services.note_detector import NoteSpec, detect_reference_note


def _default_spec() -> NoteSpec:
    return NoteSpec(
        name="Nepal Rs 5 note",
        long_side_mm=120.0,
        short_side_mm=70.0,
        tolerance_pct=5.0,
        verified_with_caliper=False,
    )


def test_perspective_warped_note_scale_within_1_percent() -> None:
    """Draw a 120x70 mm note and a 10x10 mm reference square, warp them, and verify scale < 1%."""
    settings = Settings()
    spec = _default_spec()

    # Ground-truth top-down plane at 5 px/mm (note = 600 x 350 px)
    src_w, src_h = 1600, 1200
    plane = np.full((src_h, src_w, 3), 235, dtype=np.uint8)

    # Note rectangle: 600 x 350 px (120 mm x 70 mm at 5 px/mm)
    cv2.rectangle(plane, (200, 300), (800, 650), (140, 110, 160), -1)
    cv2.rectangle(plane, (200, 300), (800, 650), (40, 30, 50), 3)

    # Known 10.0 mm x 10.0 mm test square (50 x 50 px) beside the note
    sq_pts = np.array(
        [[950.0, 400.0], [1000.0, 400.0], [1000.0, 450.0], [950.0, 450.0]],
        dtype=np.float32,
    )
    cv2.fillPoly(plane, [sq_pts.astype(np.int32)], (50, 90, 140))

    # Apply realistic mild perspective warp (camera slightly tilted)
    src_quad = np.array(
        [[0.0, 0.0], [float(src_w), 0.0], [float(src_w), float(src_h)], [0.0, float(src_h)]],
        dtype=np.float32,
    )
    dst_quad = np.array(
        [[60.0, 40.0], [1520.0, 80.0], [1560.0, 1130.0], [40.0, 1160.0]],
        dtype=np.float32,
    )
    warp_mat = cv2.getPerspectiveTransform(src_quad, dst_quad)
    warped = cv2.warpPerspective(plane, warp_mat, (src_w, src_h), borderValue=(235, 235, 235))

    result = detect_reference_note(warped, settings, spec=spec)
    assert result.found is True
    assert result.homography is not None

    # Project the warped square corners back through detected H and check measured mm
    warped_sq = cv2.perspectiveTransform(sq_pts.reshape(-1, 1, 2), warp_mat)
    rectified_sq = cv2.perspectiveTransform(warped_sq, result.homography).reshape(4, 2)

    width_px = float(np.linalg.norm(rectified_sq[1] - rectified_sq[0]))
    height_px = float(np.linalg.norm(rectified_sq[3] - rectified_sq[0]))
    measured_w_mm = width_px / result.px_per_mm
    measured_h_mm = height_px / result.px_per_mm

    assert abs(measured_w_mm - 10.0) / 10.0 < 0.01
    assert abs(measured_h_mm - 10.0) / 10.0 < 0.01


def test_partial_note_touching_border_rejected() -> None:
    settings = Settings()
    spec = _default_spec()
    img = np.full((900, 1200, 3), 235, dtype=np.uint8)
    # Draw note touching left edge (x=0)
    cv2.rectangle(img, (0, 250), (500, 580), (140, 110, 160), -1)

    result = detect_reference_note(img, settings, spec=spec)
    assert result.found is False
    assert result.reason_code == "NOTE_PARTIAL"


def test_unrelated_border_shape_does_not_report_partial_note() -> None:
    settings = Settings()
    spec = _default_spec()
    img = np.full((900, 1200, 3), 235, dtype=np.uint8)
    cv2.rectangle(img, (0, 250), (330, 580), (140, 110, 160), -1)

    result = detect_reference_note(img, settings, spec=spec)
    assert result.found is False
    assert result.reason_code == "NOTE_NOT_FOUND"


def test_distorted_aspect_ratio_note_rejected() -> None:
    settings = Settings()
    spec = _default_spec()
    img = np.full((900, 1200, 3), 235, dtype=np.uint8)
    # Draw a square 400x400 (aspect ratio 1.0 vs expected 1.714 -> > 5% off)
    cv2.rectangle(img, (300, 200), (700, 600), (140, 110, 160), -1)

    result = detect_reference_note(img, settings, spec=spec)
    assert result.found is False
    assert result.reason_code == "NOTE_DISTORTED"


def test_missing_note_rejected() -> None:
    settings = Settings()
    spec = _default_spec()
    img = np.full((900, 1200, 3), 235, dtype=np.uint8)

    result = detect_reference_note(img, settings, spec=spec)
    assert result.found is False
    assert result.reason_code == "NOTE_NOT_FOUND"


def test_rounded_corner_note_recovered_via_min_area_rect() -> None:
    """Worn/rounded corners produce >4 approxPolyDP vertices and should still be detected."""
    settings = Settings()
    spec = _default_spec()
    img = np.full((900, 1200, 3), 45, dtype=np.uint8)

    # Draw a 480x280 (120x70 mm at 4 px/mm) note with chamfered/rounded corners inside an outer frame
    cv2.rectangle(img, (20, 20), (1180, 880), (190, 190, 190), 4)
    poly = np.array(
        [
            [230, 220],
            [670, 220],
            [690, 240],
            [690, 480],
            [670, 500],
            [230, 500],
            [210, 480],
            [210, 240],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(img, [poly], (210, 195, 220))

    result = detect_reference_note(img, settings, spec=spec)
    assert result.found is True
    assert result.homography is not None
    assert result.note_aspect_error_pct < 2.0


def test_rotated_45_deg_note_detected() -> None:
    """Note rotated 45 degrees should have 4 distinct ordered corners and pass aspect check."""
    settings = Settings()
    spec = _default_spec()
    img = np.full((1200, 1200, 3), 235, dtype=np.uint8)

    rect = ((600.0, 600.0), (480.0, 280.0), 45.0)
    box = cv2.boxPoints(rect).astype(np.int32)
    cv2.fillPoly(img, [box], (145, 115, 165))

    result = detect_reference_note(img, settings, spec=spec)
    assert result.found is True
    assert result.corners is not None
    assert len({(round(float(x), 1), round(float(y), 1)) for x, y in result.corners}) == 4
    assert result.note_aspect_error_pct < 1.5


def test_unrotate_normalized_point_all_rotations() -> None:
    """Verify 0, 90, 180, 270 CCW rotation coordinate inverse mapping."""
    from app.services.hand_landmarks import _unrotate_normalized_point

    img_w, img_h = 800, 600
    orig_x, orig_y = 160.0, 420.0  # normalized (0.2, 0.7)
    arr = np.zeros((img_h, img_w), dtype=np.uint8)
    arr[int(orig_y), int(orig_x)] = 255

    for k in range(4):
        rot = np.rot90(arr, k)
        ry, rx = np.argwhere(rot == 255)[0]
        lx = (float(rx) + 0.5) / rot.shape[1]
        ly = (float(ry) + 0.5) / rot.shape[0]
        ux, uy = _unrotate_normalized_point(lx, ly, k, img_w, img_h)
        assert abs(ux - orig_x) <= 1.5
        assert abs(uy - orig_y) <= 1.5
