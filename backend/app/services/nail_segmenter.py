"""Nail region extraction and foreground segmentation (GrabCut + LAB k-means fallback)."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from app.config import Settings
from app.schemas import FingerName


@dataclass(frozen=True)
class NailSegmentationResult:
    """Segmented binary nail mask and shape quality metrics in the rotated nail crop."""

    finger: FingerName
    crop_bgr: np.ndarray
    mask: np.ndarray  # uint8 binary mask (0 or 255)
    solidity: float
    area_mm2: float
    area_plausible: bool
    used_fallback: bool
    crop_center_roi_xy: tuple[float, float]
    crop_half_width_px: int


def extract_upright_nail_crop(
    roi_bgr: np.ndarray,
    tip_xy: np.ndarray,
    dip_xy: np.ndarray,
    px_per_mm: float,
    settings: Settings,
) -> tuple[np.ndarray, tuple[float, float], int]:
    """Crop a square window around the nail center and rotate so the finger points up."""
    axis = tip_xy.astype(np.float32) - dip_xy.astype(np.float32)
    center = tip_xy.astype(np.float32) - settings.nail_center_offset_ratio * axis

    half_w_px = max(20, int(round(settings.nail_crop_half_width_mm * px_per_mm)))
    crop_size = 2 * half_w_px

    # Vector pointing up in image coords is (0, -1). Rotate axis (dx, dy) to point up.
    dx, dy = float(axis[0]), float(axis[1])
    angle_rad = np.arctan2(dy, dx)
    # In cv2.getRotationMatrix2D, positive angle rotates counter-clockwise in standard math,
    # which visually turns +x toward -y (up) when angle = rad2deg(angle_rad) + 90.
    angle_deg = float(np.degrees(angle_rad) + 90.0)

    rot_mat = cv2.getRotationMatrix2D((float(center[0]), float(center[1])), angle_deg, 1.0)
    rot_mat[0, 2] += half_w_px - float(center[0])
    rot_mat[1, 2] += half_w_px - float(center[1])

    crop_bgr = cv2.warpAffine(
        roi_bgr,
        rot_mat,
        (crop_size, crop_size),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return crop_bgr, (float(center[0]), float(center[1])), half_w_px


def _clean_largest_component(binary_mask: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Apply morphological opening, keep largest connected component, compute area & solidity."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    opened = cv2.morphologyEx(binary_mask, cv2.MORPH_OPEN, kernel, iterations=1)

    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(opened, connectivity=8)
    if num_labels <= 1:
        return np.zeros_like(binary_mask), 0.0, 0.0

    # Ignore label 0 (background); pick component with largest area closest to center
    h, w = binary_mask.shape[:2]
    cx, cy = w * 0.5, h * 0.5
    best_label = 1
    best_score = -1.0
    for lbl in range(1, num_labels):
        area = float(stats[lbl, cv2.CC_STAT_AREA])
        if area <= 0:
            continue
        bx = float(stats[lbl, cv2.CC_STAT_LEFT] + 0.5 * stats[lbl, cv2.CC_STAT_WIDTH])
        by = float(stats[lbl, cv2.CC_STAT_TOP] + 0.5 * stats[lbl, cv2.CC_STAT_HEIGHT])
        dist = float(np.hypot(bx - cx, by - cy))
        score = area / (1.0 + dist * 0.05)
        if score > best_score:
            best_score = score
            best_label = lbl

    clean = np.where(labels == best_label, np.uint8(255), np.uint8(0))
    contours, _ = cv2.findContours(clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return clean, 0.0, 0.0

    largest_cnt = max(contours, key=cv2.contourArea)
    area_px = float(cv2.contourArea(largest_cnt))
    hull = cv2.convexHull(largest_cnt)
    hull_area = float(cv2.contourArea(hull))
    solidity = float(area_px / hull_area) if hull_area > 0 else 0.0
    return clean, area_px, min(1.0, solidity)


def _segment_with_grabcut(
    crop_bgr: np.ndarray,
    px_per_mm: float,
    iterations: int,
) -> np.ndarray:
    h, w = crop_bgr.shape[:2]
    center = (w // 2, h // 2)

    gc_mask = np.full((h, w), cv2.GC_PR_BGD, dtype=np.uint8)
    # Outer ellipse: everything outside is definite background
    outer_axes = (max(8, int(round(9.5 * px_per_mm))), max(10, int(round(11.5 * px_per_mm))))
    outer_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.ellipse(outer_mask, center, outer_axes, 0, 0, 360, 255, -1)
    gc_mask[outer_mask == 0] = cv2.GC_BGD

    # Mid probable foreground ellipse
    mid_axes = (max(5, int(round(5.5 * px_per_mm))), max(6, int(round(7.0 * px_per_mm))))
    cv2.ellipse(gc_mask, center, mid_axes, 0, 0, 360, int(cv2.GC_PR_FGD), -1)

    # Small inner ellipse: definite foreground
    inner_axes = (max(3, int(round(2.5 * px_per_mm))), max(3, int(round(3.2 * px_per_mm))))
    cv2.ellipse(gc_mask, center, inner_axes, 0, 0, 360, int(cv2.GC_FGD), -1)

    bgd_model = np.zeros((1, 65), dtype=np.float64)
    fgd_model = np.zeros((1, 65), dtype=np.float64)

    cv2.grabCut(
        crop_bgr,
        gc_mask,
        None,
        bgd_model,
        fgd_model,
        iterations,
        cv2.GC_INIT_WITH_MASK,
    )
    fg = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), np.uint8(255), np.uint8(0))
    return fg


def _segment_with_lab_kmeans(crop_bgr: np.ndarray, px_per_mm: float) -> np.ndarray:
    """Fallback segmentation using k-means (k=3) in LAB color space."""
    h, w = crop_bgr.shape[:2]
    lab = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2LAB)
    pixels = lab.reshape(-1, 3).astype(np.float32)

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    _, labels, _ = cv2.kmeans(pixels, 3, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    label_img = labels.reshape(h, w)

    # Pick the cluster most concentrated inside the small inner ellipse
    inner_mask = np.zeros((h, w), dtype=np.uint8)
    inner_axes = (max(3, int(round(2.5 * px_per_mm))), max(3, int(round(3.2 * px_per_mm))))
    cv2.ellipse(inner_mask, (w // 2, h // 2), inner_axes, 0, 0, 360, 255, -1)

    inner_labels = label_img[inner_mask > 0]
    counts = np.bincount(inner_labels, minlength=3)
    target_cluster = int(np.argmax(counts))

    # Restrict to outer ellipse so background outside finger isn't included
    outer_mask = np.zeros((h, w), dtype=np.uint8)
    outer_axes = (max(8, int(round(9.5 * px_per_mm))), max(10, int(round(11.5 * px_per_mm))))
    cv2.ellipse(outer_mask, (w // 2, h // 2), outer_axes, 0, 0, 360, 255, -1)

    fg = np.where((label_img == target_cluster) & (outer_mask > 0), np.uint8(255), np.uint8(0))
    return fg


def segment_nail(
    roi_bgr: np.ndarray,
    finger: FingerName,
    tip_xy: np.ndarray,
    dip_xy: np.ndarray,
    px_per_mm: float,
    settings: Settings,
) -> NailSegmentationResult:
    """Isolate the nail plate in the calibrated ROI using GrabCut with LAB k-means fallback."""
    crop_bgr, center_xy, half_w_px = extract_upright_nail_crop(
        roi_bgr, tip_xy, dip_xy, px_per_mm, settings
    )

    used_fallback = False
    clean_mask = np.zeros(crop_bgr.shape[:2], dtype=np.uint8)
    area_px = 0.0
    solidity = 0.0

    try:
        gc_raw = _segment_with_grabcut(crop_bgr, px_per_mm, settings.grabcut_iterations)
        clean_mask, area_px, solidity = _clean_largest_component(gc_raw)
    except cv2.error:
        area_px = 0.0

    area_mm2 = area_px / (px_per_mm * px_per_mm)
    plausible = settings.nail_min_area_mm2 <= area_mm2 <= settings.nail_max_area_mm2

    if not plausible or solidity < settings.nail_min_solidity * 0.6:
        km_raw = _segment_with_lab_kmeans(crop_bgr, px_per_mm)
        km_mask, km_area_px, km_solidity = _clean_largest_component(km_raw)
        km_area_mm2 = km_area_px / (px_per_mm * px_per_mm)
        km_plausible = settings.nail_min_area_mm2 <= km_area_mm2 <= settings.nail_max_area_mm2
        if km_plausible or km_area_px > area_px:
            clean_mask = km_mask
            area_px = km_area_px
            solidity = km_solidity
            area_mm2 = km_area_mm2
            plausible = km_plausible
            used_fallback = True

    return NailSegmentationResult(
        finger=finger,
        crop_bgr=crop_bgr,
        mask=clean_mask,
        solidity=round(solidity, 4),
        area_mm2=round(area_mm2, 2),
        area_plausible=plausible,
        used_fallback=used_fallback,
        crop_center_roi_xy=center_xy,
        crop_half_width_px=half_w_px,
    )
