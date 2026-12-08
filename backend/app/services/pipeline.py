"""Shared end-to-end measurement pipeline used by API routes and evaluation scripts."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import uuid

import cv2
import numpy as np

from app.config import Settings
from app.schemas import (
    FingerMeasurement,
    HandSide,
    ManualNailPoints,
    MeasureRetakeResponse,
    MeasureSuccessResponse,
    PhotoType,
    QualityMetrics,
    ScaleInfo,
)
from app.services.hand_landmarks import (
    FINGER_LANDMARK_INDICES,
    PHOTO_TYPE_FINGERS,
    HandLandmarksResult,
    detect_hand_and_warp_roi,
)
from app.services.image_io import DecodedImage, decode_and_normalize
from app.services.measure import load_calibration, measure_nail_width
from app.services.nail_segmenter import NailSegmentationResult, segment_nail
from app.services.note_detector import NoteDetectionResult, detect_reference_note, load_note_spec
from app.services.quality import QualityResult, check_image_quality
from app.services.size_matcher import load_size_chart, match_size


@dataclass
class PipelineArtifacts:
    """In-memory intermediate artifacts for optional dev debug rendering or evaluation."""

    response: MeasureSuccessResponse | MeasureRetakeResponse
    decoded: DecodedImage | None = None
    quality: QualityResult | None = None
    note: NoteDetectionResult | None = None
    hand: HandLandmarksResult | None = None
    segmentations: list[NailSegmentationResult] = field(default_factory=list)


def render_debug_overlay(artifacts: PipelineArtifacts) -> np.ndarray | None:
    """Render note outline, landmarks, crop windows, and nail masks onto an in-memory canvas."""
    if artifacts.decoded is None:
        return None
    canvas = artifacts.decoded.bgr.copy()

    if artifacts.note and artifacts.note.corners is not None:
        pts = artifacts.note.corners.astype(np.int32).reshape((-1, 1, 2))
        cv2.polylines(canvas, [pts], isClosed=True, color=(60, 180, 75), thickness=3)

    if artifacts.hand and artifacts.hand.orig_landmarks is not None:
        for idx, (lx, ly) in enumerate(artifacts.hand.orig_landmarks):
            color = (0, 165, 255) if idx in {4, 8, 12, 16, 20} else (255, 200, 0)
            cv2.circle(canvas, (int(round(lx)), int(round(ly))), 5, color, -1)

    if artifacts.hand and artifacts.hand.roi_bgr is not None and artifacts.segmentations:
        roi_vis = artifacts.hand.roi_bgr.copy()
        for seg in artifacts.segmentations:
            cx, cy = seg.crop_center_roi_xy
            hw = seg.crop_half_width_px
            cv2.rectangle(
                roi_vis,
                (int(round(cx - hw)), int(round(cy - hw))),
                (int(round(cx + hw)), int(round(cy + hw))),
                (255, 140, 0),
                2,
            )

        # Compose original + ROI + nail crop strip horizontally for easy inspection
        target_h = canvas.shape[0]
        roi_scale = target_h / max(1, roi_vis.shape[0])
        roi_resized = cv2.resize(
            roi_vis,
            (max(1, int(round(roi_vis.shape[1] * roi_scale))), target_h),
            interpolation=cv2.INTER_AREA,
        )

        crop_tiles: list[np.ndarray] = []
        for seg in artifacts.segmentations:
            overlay = seg.crop_bgr.copy()
            colored = np.zeros_like(overlay)
            colored[:, :, 2] = 220
            mask_bool = seg.mask > 0
            overlay[mask_bool] = cv2.addWeighted(overlay, 0.55, colored, 0.45, 0)[mask_bool]
            cv2.putText(
                overlay,
                f"{seg.finger} s={seg.solidity:.2f}",
                (8, 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                2,
            )
            crop_tiles.append(cv2.resize(overlay, (220, 220)))

        strip_h = 220
        strip_w = max(canvas.shape[1] + roi_resized.shape[1], max(1, len(crop_tiles)) * 220)
        combined = np.full(
            (target_h + strip_h, strip_w, 3), 246, dtype=np.uint8
        )
        combined[:target_h, : canvas.shape[1]] = canvas
        combined[:target_h, canvas.shape[1] : canvas.shape[1] + roi_resized.shape[1]] = roi_resized
        for i, tile in enumerate(crop_tiles):
            combined[target_h : target_h + strip_h, i * 220 : (i + 1) * 220] = tile
        return combined

    return canvas


def _maybe_save_debug_overlay(
    artifacts: PipelineArtifacts,
    settings: Settings,
    request_id: str,
    save_debug: bool,
) -> None:
    if not (save_debug and settings.is_dev):
        return
    overlay = render_debug_overlay(artifacts)
    if overlay is None:
        return
    settings.debug_output_dir.mkdir(parents=True, exist_ok=True)
    out_path = settings.debug_output_dir / f"{request_id}.png"
    cv2.imwrite(str(out_path), overlay)


def run_measurement_pipeline(
    raw_bytes: bytes,
    hand: HandSide,
    photo_type: PhotoType,
    settings: Settings,
    request_id: str | None = None,
    save_debug: bool = False,
) -> PipelineArtifacts:
    """Execute the full in-memory nail sizing pipeline and return response + diagnostics."""
    req_id = request_id or str(uuid.uuid4())
    decoded = decode_and_normalize(raw_bytes, max_long_side_px=settings.image_max_long_side_px)
    quality = check_image_quality(decoded.bgr, settings)

    if not quality.passed and quality.reason_code is not None:
        resp = MeasureRetakeResponse(
            request_id=req_id,
            reason_code=quality.reason_code,
            message=quality.message,
        )
        artifacts = PipelineArtifacts(response=resp, decoded=decoded, quality=quality)
        _maybe_save_debug_overlay(artifacts, settings, req_id, save_debug)
        return artifacts

    note_spec = load_note_spec(settings)
    note = detect_reference_note(decoded.bgr, settings, spec=note_spec)
    if not note.found or note.homography is None:
        resp = MeasureRetakeResponse(
            request_id=req_id,
            reason_code=note.reason_code or "NOTE_NOT_FOUND",
            message=note.message,
        )
        artifacts = PipelineArtifacts(response=resp, decoded=decoded, quality=quality, note=note)
        _maybe_save_debug_overlay(artifacts, settings, req_id, save_debug)
        return artifacts

    hand_res = detect_hand_and_warp_roi(
        decoded.bgr,
        note.homography,
        note.px_per_mm,
        selected_hand=hand,
        photo_type=photo_type,
        settings=settings,
    )
    if (
        not hand_res.detected
        or hand_res.roi_bgr is None
        or hand_res.roi_landmarks is None
        or hand_res.landmark_scores is None
    ):
        resp = MeasureRetakeResponse(
            request_id=req_id,
            reason_code=hand_res.reason_code or "HAND_NOT_FOUND",
            message=hand_res.message,
        )
        artifacts = PipelineArtifacts(
            response=resp, decoded=decoded, quality=quality, note=note, hand=hand_res
        )
        _maybe_save_debug_overlay(artifacts, settings, req_id, save_debug)
        return artifacts

    calibration = load_calibration(settings)
    chart = load_size_chart(settings)
    target_fingers = PHOTO_TYPE_FINGERS[photo_type]

    segmentations: list[NailSegmentationResult] = []
    finger_results: list[FingerMeasurement] = []
    warnings = list(hand_res.warnings)

    for finger in target_fingers:
        tip_idx, dip_idx = FINGER_LANDMARK_INDICES[finger]
        tip_xy = hand_res.roi_landmarks[tip_idx]
        dip_xy = hand_res.roi_landmarks[dip_idx]
        lm_score = float(min(hand_res.landmark_scores[tip_idx], hand_res.landmark_scores[dip_idx]))

        seg = segment_nail(
            hand_res.roi_bgr,
            finger=finger,
            tip_xy=tip_xy,
            dip_xy=dip_xy,
            px_per_mm=note.px_per_mm,
            settings=settings,
        )
        segmentations.append(seg)

        measured = measure_nail_width(
            seg=seg,
            px_per_mm=note.px_per_mm,
            landmark_score=lm_score,
            note_aspect_error_pct=note.note_aspect_error_pct,
            note_tolerance_pct=note_spec.tolerance_pct,
            calibration=calibration,
            settings=settings,
        )
        matched = match_size(measured.width_mm, chart, settings)
        if matched.message:
            warnings.append(f"{finger}: {matched.message}")

        finger_results.append(
            FingerMeasurement(
                finger=finger,
                raw_width_mm=measured.raw_width_mm,
                width_mm=measured.width_mm,
                size=matched.size,
                alt_size=matched.alt_size,
                between_sizes=matched.between_sizes,
                out_of_range=matched.out_of_range,
                confidence=measured.confidence,
                needs_review=measured.needs_review or matched.needs_review,
            )
        )

    success_resp = MeasureSuccessResponse(
        request_id=req_id,
        hand=hand,
        photo_type=photo_type,
        scale=ScaleInfo(
            px_per_mm=note.px_per_mm,
            note_aspect_error_pct=note.note_aspect_error_pct,
        ),
        fingers=finger_results,
        quality=QualityMetrics(
            blur_score=quality.blur_score,
            brightness=quality.brightness,
            glare_pct=quality.glare_pct,
            note_visible=True,
            hand_detected=True,
        ),
        warnings=warnings,
        message="",
    )
    artifacts = PipelineArtifacts(
        response=success_resp,
        decoded=decoded,
        quality=quality,
        note=note,
        hand=hand_res,
        segmentations=segmentations,
    )
    _maybe_save_debug_overlay(artifacts, settings, req_id, save_debug)
    return artifacts


def run_manual_points_measurement(
    raw_bytes: bytes,
    hand: HandSide,
    photo_type: PhotoType,
    points_json: str,
    settings: Settings,
) -> MeasureSuccessResponse | MeasureRetakeResponse:
    """Measure widths from user-tapped nail edge points using the detected note homography."""
    req_id = str(uuid.uuid4())
    decoded = decode_and_normalize(raw_bytes, max_long_side_px=settings.image_max_long_side_px)
    quality = check_image_quality(decoded.bgr, settings)
    note = detect_reference_note(decoded.bgr, settings)

    if not note.found or note.homography is None:
        return MeasureRetakeResponse(
            request_id=req_id,
            reason_code=note.reason_code or "NOTE_NOT_FOUND",
            message=note.message,
        )

    raw_items = json.loads(points_json)
    parsed_points = [ManualNailPoints(**item) for item in raw_items]
    calibration = load_calibration(settings)
    chart = load_size_chart(settings)

    finger_results: list[FingerMeasurement] = []
    warnings: list[str] = []

    for item in parsed_points:
        pts = np.array([[item.p1], [item.p2]], dtype=np.float32)
        pts_scaled = pts * decoded.scale_factor
        warped = cv2.perspectiveTransform(pts_scaled, note.homography).reshape(2, 2)
        raw_mm = float(np.linalg.norm(warped[1] - warped[0])) / note.px_per_mm
        width_mm = round(
            calibration.slope * raw_mm + calibration.intercept,
            2,
        )
        matched = match_size(width_mm, chart, settings)
        if matched.message:
            warnings.append(f"{item.finger}: {matched.message}")
        finger_results.append(
            FingerMeasurement(
                finger=item.finger,
                raw_width_mm=round(raw_mm, 2),
                width_mm=width_mm,
                size=matched.size,
                alt_size=matched.alt_size,
                between_sizes=matched.between_sizes,
                out_of_range=matched.out_of_range,
                confidence=0.9,
                needs_review=matched.needs_review,
            )
        )

    return MeasureSuccessResponse(
        request_id=req_id,
        hand=hand,
        photo_type=photo_type,
        scale=ScaleInfo(
            px_per_mm=note.px_per_mm,
            note_aspect_error_pct=note.note_aspect_error_pct,
        ),
        fingers=finger_results,
        quality=QualityMetrics(
            blur_score=quality.blur_score,
            brightness=quality.brightness,
            glare_pct=quality.glare_pct,
            note_visible=True,
            hand_detected=True,
        ),
        warnings=warnings,
        message="",
    )
