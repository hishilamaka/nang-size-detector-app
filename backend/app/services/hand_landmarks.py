"""MediaPipe Tasks HandLandmarker wrapper and top-down ROI warping."""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

from app.config import Settings
from app.schemas import FingerName, HandSide, PhotoType, RetakeReasonCode

FINGER_LANDMARK_INDICES: dict[FingerName, tuple[int, int]] = {
    "thumb": (4, 3),
    "index": (8, 7),
    "middle": (12, 11),
    "ring": (16, 15),
    "little": (20, 19),
}

PHOTO_TYPE_FINGERS: dict[PhotoType, tuple[FingerName, ...]] = {
    "fingers": ("index", "middle", "ring", "little"),
    "thumb": ("thumb",),
}


@dataclass(frozen=True)
class HandLandmarksResult:
    """Detected hand landmarks mapped into the calibrated top-down ROI plane."""

    detected: bool
    roi_bgr: np.ndarray | None = None
    roi_landmarks: np.ndarray | None = None  # shape (21, 2) in ROI pixel coords
    orig_landmarks: np.ndarray | None = None  # shape (21, 2) in original pixel coords
    landmark_scores: np.ndarray | None = None  # shape (21,) visibility/presence scores
    roi_offset_xy: tuple[float, float] = (0.0, 0.0)
    warnings: list[str] = field(default_factory=list)
    reason_code: RetakeReasonCode | None = None
    message: str = ""


@lru_cache(maxsize=2)
def _get_landmarker(
    model_path_str: str,
    min_detection_confidence: float,
    min_presence_confidence: float,
) -> vision.HandLandmarker:
    model_path = Path(model_path_str)
    if not model_path.exists():
        raise FileNotFoundError(
            f"MediaPipe model not found at {model_path}. Run `python scripts/download_model.py`."
        )
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.IMAGE,
        num_hands=1,
        min_hand_detection_confidence=min_detection_confidence,
        min_hand_presence_confidence=min_presence_confidence,
    )
    return vision.HandLandmarker.create_from_options(options)


def _unrotate_normalized_point(
    lx: float,
    ly: float,
    k: int,
    img_w: int,
    img_h: int,
) -> tuple[float, float]:
    """Map normalized (x, y) from a np.rot90(..., k) image back to original pixel coords."""
    if k == 0:
        return lx * img_w, ly * img_h
    if k == 1:
        return (1.0 - ly) * img_w, lx * img_h
    if k == 2:
        return (1.0 - lx) * img_w, (1.0 - ly) * img_h
    return ly * img_w, (1.0 - lx) * img_h


def _detect_with_rotations(
    landmarker: vision.HandLandmarker,
    rgb: np.ndarray,
):
    """Run HandLandmarker on 0, 90, 180, 270 degree CCW rotations until a hand is found."""
    last_detection = None
    for k in range(4):
        rotated = rgb if k == 0 else np.ascontiguousarray(np.rot90(rgb, k))
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rotated)
        detection = landmarker.detect(mp_image)
        last_detection = detection
        if detection.hand_landmarks:
            return detection, k
    return last_detection, 0


def detect_hand_and_warp_roi(
    bgr: np.ndarray,
    homography: np.ndarray,
    px_per_mm: float,
    selected_hand: HandSide,
    photo_type: PhotoType,
    settings: Settings,
) -> HandLandmarksResult:
    """Run MediaPipe HandLandmarker on the unwarped image and warp the hand ROI."""
    img_h, img_w = bgr.shape[:2]
    rgb = np.ascontiguousarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))

    landmarker = _get_landmarker(
        str(settings.model_path),
        settings.hand_min_detection_confidence,
        settings.hand_min_presence_confidence,
    )
    detection, rot_k = _detect_with_rotations(landmarker, rgb)

    if detection is None or not detection.hand_landmarks:
        return HandLandmarksResult(
            detected=False,
            reason_code="HAND_NOT_FOUND",
            message="Could not detect your hand. Keep your hand flat in clear light and retake.",
        )

    hand_lms = detection.hand_landmarks[0]
    orig_pts = np.array(
        [list(_unrotate_normalized_point(lm.x, lm.y, rot_k, img_w, img_h)) for lm in hand_lms],
        dtype=np.float32,
    )
    scores = np.array(
        [
            float(
                lm.visibility
                if getattr(lm, "visibility", None) is not None and lm.visibility > 0
                else (
                    lm.presence
                    if getattr(lm, "presence", None) is not None and lm.presence > 0
                    else 0.85
                )
            )
            for lm in hand_lms
        ],
        dtype=np.float32,
    )

    warnings: list[str] = []
    if detection.handedness and detection.handedness[0]:
        mp_label = detection.handedness[0][0].category_name.strip().lower()
        if mp_label in {"left", "right"} and mp_label != selected_hand:
            warnings.append(
                f"Handedness detector saw '{mp_label}', using selected '{selected_hand}' hand."
            )

    required_fingers = PHOTO_TYPE_FINGERS[photo_type]
    for finger in required_fingers:
        tip_idx, dip_idx = FINGER_LANDMARK_INDICES[finger]
        tip_x, tip_y = orig_pts[tip_idx]
        dip_x, dip_y = orig_pts[dip_idx]
        if not (0.0 <= tip_x < img_w and 0.0 <= tip_y < img_h):
            return HandLandmarksResult(
                detected=False,
                orig_landmarks=orig_pts,
                reason_code="FINGERS_MISSING",
                message="One or more required fingers are outside the frame. Center your hand and retake.",
            )
        if float(np.linalg.norm(orig_pts[tip_idx] - orig_pts[dip_idx])) < 5.0:
            return HandLandmarksResult(
                detected=False,
                orig_landmarks=orig_pts,
                reason_code="FINGERS_MISSING",
                message="Please flatten and separate your fingers clearly in view, then retake.",
            )

    warped_pts = cv2.perspectiveTransform(orig_pts.reshape(-1, 1, 2), homography).reshape(-1, 2)

    margin_px = settings.hand_roi_margin_mm * px_per_mm
    max_w_px = settings.hand_roi_max_width_mm * px_per_mm
    max_h_px = settings.hand_roi_max_height_mm * px_per_mm

    min_x = float(np.min(warped_pts[:, 0]) - margin_px)
    max_x = float(np.max(warped_pts[:, 0]) + margin_px)
    min_y = float(np.min(warped_pts[:, 1]) - margin_px)
    max_y = float(np.max(warped_pts[:, 1]) + margin_px)

    roi_w = max_x - min_x
    roi_h = max_y - min_y
    if roi_w > max_w_px:
        cx = 0.5 * (min_x + max_x)
        min_x = cx - 0.5 * max_w_px
        roi_w = max_w_px
    if roi_h > max_h_px:
        cy = 0.5 * (min_y + max_y)
        min_y = cy - 0.5 * max_h_px
        roi_h = max_h_px

    roi_w_px = max(64, int(round(roi_w)))
    roi_h_px = max(64, int(round(roi_h)))

    translation = np.array(
        [[1.0, 0.0, -min_x], [0.0, 1.0, -min_y], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )
    h_roi = translation @ homography.astype(np.float64)
    roi_bgr = cv2.warpPerspective(
        bgr,
        h_roi,
        (roi_w_px, roi_h_px),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    roi_landmarks = warped_pts - np.array([min_x, min_y], dtype=np.float32)

    return HandLandmarksResult(
        detected=True,
        roi_bgr=roi_bgr,
        roi_landmarks=roi_landmarks,
        orig_landmarks=orig_pts,
        landmark_scores=scores,
        roi_offset_xy=(min_x, min_y),
        warnings=warnings,
    )
