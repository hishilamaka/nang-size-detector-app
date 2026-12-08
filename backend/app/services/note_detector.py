"""Reference banknote (Nepali Rs 5) detection, validation, and homography computation."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from app.config import Settings, load_json_data
from app.schemas import RetakeReasonCode


@dataclass(frozen=True)
class NoteSpec:
    """Physical dimensions and aspect tolerance of the reference banknote."""

    name: str
    long_side_mm: float
    short_side_mm: float
    tolerance_pct: float
    verified_with_caliper: bool


@dataclass(frozen=True)
class NoteDetectionResult:
    """Result of detecting the reference note and computing its top-down homography."""

    found: bool
    px_per_mm: float = 0.0
    note_aspect_error_pct: float = 0.0
    homography: np.ndarray | None = None
    corners: np.ndarray | None = None
    plane_width_px: int = 0
    plane_height_px: int = 0
    reason_code: RetakeReasonCode | None = None
    message: str = ""


def load_note_spec(settings: Settings) -> NoteSpec:
    """Load note dimensions from note_spec.json."""
    raw = load_json_data(settings.note_spec_path)
    return NoteSpec(
        name=str(raw["name"]),
        long_side_mm=float(raw["long_side_mm"]),
        short_side_mm=float(raw["short_side_mm"]),
        tolerance_pct=float(raw["tolerance_pct"]),
        verified_with_caliper=bool(raw.get("verified_with_caliper", False)),
    )


def order_quad_corners(pts: np.ndarray) -> np.ndarray:
    """Order 4 corner points clockwise as top-left, top-right, bottom-right, bottom-left."""
    pts = pts.reshape(4, 2).astype(np.float32)
    center = pts.mean(axis=0)
    angles = np.arctan2(pts[:, 1] - center[1], pts[:, 0] - center[0])
    cw_pts = pts[np.argsort(angles)]
    tl_idx = min(
        range(4),
        key=lambda i: (float(cw_pts[i, 0] + cw_pts[i, 1]), float(cw_pts[i, 1]), float(cw_pts[i, 0])),
    )
    return np.roll(cw_pts, -tl_idx, axis=0).astype(np.float32)


def _touches_border(pts: np.ndarray, width: int, height: int, margin: int) -> bool:
    xs = pts[:, 0]
    ys = pts[:, 1]
    return bool(
        np.any(xs <= margin)
        or np.any(ys <= margin)
        or np.any(xs >= width - 1 - margin)
        or np.any(ys >= height - 1 - margin)
    )


def _morph_kernel(img_w: int, img_h: int) -> np.ndarray:
    """Compute an odd closing kernel size scaled to image resolution."""
    k = max(5, int(round(max(img_w, img_h) / 180.0)) | 1)
    return cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))


def _contours_from_mask(mask: np.ndarray, kernel: np.ndarray) -> list[np.ndarray]:
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
    contours, _ = cv2.findContours(closed, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    return list(contours)


def _extract_canny_contours(gray: np.ndarray, img_w: int, img_h: int) -> list[np.ndarray]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    kernel = _morph_kernel(img_w, img_h)
    contours: list[np.ndarray] = []
    for low, high in ((30, 100), (50, 150)):
        edges = cv2.Canny(blurred, low, high)
        contours.extend(_contours_from_mask(edges, kernel))
    return contours


def _extract_otsu_contours(gray: np.ndarray, img_w: int, img_h: int) -> list[np.ndarray]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    _, otsu = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    kernel = _morph_kernel(img_w, img_h)
    contours: list[np.ndarray] = []
    contours.extend(_contours_from_mask(otsu, kernel))
    contours.extend(_contours_from_mask(255 - otsu, kernel))
    return contours


def _extract_saturation_contours(bgr: np.ndarray, img_w: int, img_h: int) -> list[np.ndarray]:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    sat_blur = cv2.GaussianBlur(hsv[..., 1], (5, 5), 0)
    _, sat_otsu = cv2.threshold(sat_blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    sat_range = cv2.inRange(hsv, (0, 22, 40), (179, 255, 245))
    kernel = _morph_kernel(img_w, img_h)
    contours: list[np.ndarray] = []
    contours.extend(_contours_from_mask(sat_otsu, kernel))
    contours.extend(_contours_from_mask(255 - sat_otsu, kernel))
    contours.extend(_contours_from_mask(sat_range, kernel))
    return contours


def _extract_adaptive_contours(gray: np.ndarray, img_w: int, img_h: int) -> list[np.ndarray]:
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    block_size = max(31, int(round(min(img_w, img_h) * 0.05)) | 1)
    kernel = _morph_kernel(img_w, img_h)
    contours: list[np.ndarray] = []
    for thresh_type in (cv2.THRESH_BINARY_INV, cv2.THRESH_BINARY):
        adapt = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, thresh_type, block_size, 5
        )
        contours.extend(_contours_from_mask(adapt, kernel))
    return contours


def _extract_quad_from_contour(
    contour: np.ndarray,
    area: float,
    min_rectangularity: float = 0.85,
) -> tuple[np.ndarray, bool] | None:
    """Return ordered 4 corners and whether they came from exact polygon approximation."""
    peri = cv2.arcLength(contour, True)
    if peri <= 0:
        return None

    for eps_factor in (0.015, 0.02, 0.03):
        approx = cv2.approxPolyDP(contour, eps_factor * peri, True)
        if len(approx) == 4 and cv2.isContourConvex(approx):
            poly_area = float(cv2.contourArea(approx))
            if poly_area > 0 and min(area, poly_area) / max(area, poly_area) >= 0.93:
                return order_quad_corners(approx), True

    hull = cv2.convexHull(contour)
    hull_area = float(cv2.contourArea(hull))
    if hull_area > 0 and (area / hull_area) >= 0.88:
        hull_peri = cv2.arcLength(hull, True)
        if hull_peri > 0:
            for eps_factor in (0.015, 0.02, 0.03):
                approx = cv2.approxPolyDP(hull, eps_factor * hull_peri, True)
                if len(approx) == 4 and cv2.isContourConvex(approx):
                    poly_area = float(cv2.contourArea(approx))
                    if poly_area > 0 and min(area, poly_area) / max(area, poly_area) >= 0.93:
                        return order_quad_corners(approx), True

    rect = cv2.minAreaRect(contour)
    rw, rh = rect[1]
    if min(rw, rh) < 10.0:
        return None
    rectangularity = area / float(rw * rh)
    if rectangularity < min_rectangularity:
        return None
    box = cv2.boxPoints(rect)
    return order_quad_corners(box), False


def _evaluate_contour_candidates(
    contours: list[np.ndarray],
    img_w: int,
    img_h: int,
    settings: Settings,
    spec: NoteSpec,
) -> tuple[NoteDetectionResult | None, RetakeReasonCode | None]:
    img_area = float(img_w * img_h)
    min_area = settings.note_area_min_fraction * img_area
    max_area = settings.note_area_max_fraction * img_area
    expected_ratio = spec.long_side_mm / spec.short_side_mm

    best_result: NoteDetectionResult | None = None
    best_score = float("inf")
    saw_partial = False
    saw_distorted = False

    in_range: list[tuple[float, np.ndarray]] = []
    for contour in contours:
        area = float(cv2.contourArea(contour))
        if min_area <= area <= max_area:
            in_range.append((area, contour))
    in_range.sort(key=lambda item: item[0], reverse=True)

    for area, contour in in_range[:30]:
        extracted = _extract_quad_from_contour(contour, area)
        if extracted is None:
            continue
        corners, is_exact_poly = extracted

        touches_border = _touches_border(
            contour.reshape(-1, 2), img_w, img_h, settings.note_border_margin_px
        ) or _touches_border(corners, img_w, img_h, settings.note_border_margin_px)

        top_len = float(np.linalg.norm(corners[1] - corners[0]))
        bottom_len = float(np.linalg.norm(corners[2] - corners[3]))
        left_len = float(np.linalg.norm(corners[3] - corners[0]))
        right_len = float(np.linalg.norm(corners[2] - corners[1]))

        if min(top_len, bottom_len, left_len, right_len) < 10.0:
            continue

        w_avg = 0.5 * (top_len + bottom_len)
        h_avg = 0.5 * (left_len + right_len)
        long_px = max(w_avg, h_avg)
        short_px = min(w_avg, h_avg)
        if short_px <= 0:
            continue

        # Check opposite-side parallelism / foreshortening
        w_diff_pct = abs(top_len - bottom_len) / max(top_len, bottom_len) * 100.0
        h_diff_pct = abs(left_len - right_len) / max(left_len, right_len) * 100.0
        measured_ratio = long_px / short_px
        aspect_error_pct = abs(measured_ratio - expected_ratio) / expected_ratio * 100.0

        if touches_border:
            if aspect_error_pct <= max(spec.tolerance_pct * 4.0, 25.0) and max(
                w_diff_pct, h_diff_pct
            ) <= 25.0:
                saw_partial = True
            continue

        if aspect_error_pct > spec.tolerance_pct or max(w_diff_pct, h_diff_pct) > 25.0:
            saw_distorted = True
            continue

        px_per_mm = settings.target_px_per_mm
        if w_avg >= h_avg:
            dst_w_px = int(round(spec.long_side_mm * px_per_mm))
            dst_h_px = int(round(spec.short_side_mm * px_per_mm))
        else:
            dst_w_px = int(round(spec.short_side_mm * px_per_mm))
            dst_h_px = int(round(spec.long_side_mm * px_per_mm))

        dst_corners = np.array(
            [
                [0.0, 0.0],
                [float(dst_w_px), 0.0],
                [float(dst_w_px), float(dst_h_px)],
                [0.0, float(dst_h_px)],
            ],
            dtype=np.float32,
        )
        homography = cv2.getPerspectiveTransform(corners, dst_corners)

        # Slightly prefer exact 4-corner perspective quads over minAreaRect box approximations
        candidate_score = aspect_error_pct + (0.0 if is_exact_poly else 0.5)
        if candidate_score < best_score:
            best_score = candidate_score
            best_result = NoteDetectionResult(
                found=True,
                px_per_mm=px_per_mm,
                note_aspect_error_pct=round(aspect_error_pct, 2),
                homography=homography,
                corners=corners,
                plane_width_px=dst_w_px,
                plane_height_px=dst_h_px,
            )

    if best_result is not None:
        return best_result, None
    if saw_partial:
        return None, "NOTE_PARTIAL"
    if saw_distorted:
        return None, "NOTE_DISTORTED"
    return None, None


def detect_reference_note(
    bgr: np.ndarray,
    settings: Settings,
    spec: NoteSpec | None = None,
) -> NoteDetectionResult:
    """Locate the Nepali Rs 5 note and compute a top-down homography at target px/mm."""
    note_spec = spec or load_note_spec(settings)
    img_h, img_w = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    extractors = (
        lambda: _extract_canny_contours(gray, img_w, img_h),
        lambda: _extract_otsu_contours(gray, img_w, img_h),
        lambda: _extract_saturation_contours(bgr, img_w, img_h),
        lambda: _extract_adaptive_contours(gray, img_w, img_h),
    )

    failure_reason: RetakeReasonCode | None = None
    for extract in extractors:
        contours = extract()
        result, stage_reason = _evaluate_contour_candidates(
            contours, img_w, img_h, settings, note_spec
        )
        if result is not None:
            return result
        if failure_reason is None and stage_reason is not None:
            failure_reason = stage_reason

    final_reason = failure_reason or "NOTE_NOT_FOUND"
    messages: dict[RetakeReasonCode, str] = {
        "NOTE_PARTIAL": "The note is cut off. Move it fully into the frame and retake.",
        "NOTE_DISTORTED": "The note looks tilted or distorted. Hold the phone flat above the table and retake.",
        "NOTE_NOT_FOUND": "Could not find the Nepali Rs 5 note. Place it flat beside your hand on a plain surface and retake.",
    }
    return NoteDetectionResult(
        found=False,
        reason_code=final_reason,
        message=messages[final_reason],
    )
