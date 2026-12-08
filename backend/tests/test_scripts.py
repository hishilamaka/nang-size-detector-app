"""Tests for Phase C debug, evaluation, and participant-split calibration scripts."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from app.config import get_settings
from app.services.hand_landmarks import HandLandmarksResult
from scripts.draw_debug import generate_debug_overlay
from scripts.evaluate import run_evaluation
from scripts.fit_calibration import fit_and_evaluate_calibration, write_calibration_file


def _write_synthetic_photo(path: Path) -> np.ndarray:
    img = np.full((900, 1200, 3), 175, dtype=np.uint8)
    rng = np.random.default_rng(11)
    img = np.clip(
        img.astype(np.int16) + rng.integers(-18, 19, size=img.shape, dtype=np.int16),
        0,
        255,
    ).astype(np.uint8)

    # Rs 5 note at 5 px/mm -> 600 x 350 px
    cv2.rectangle(img, (60, 260), (660, 610), (145, 115, 165), -1)
    cv2.rectangle(img, (60, 260), (660, 610), (40, 30, 50), 3)

    orig_lms = np.zeros((21, 2), dtype=np.float32)
    for tip_idx, dip_idx, cx, nail_w in [
        (8, 7, 760, 50),
        (12, 11, 880, 55),
        (16, 15, 1000, 46),
        (20, 19, 1110, 38),
    ]:
        cv2.rectangle(img, (cx - 36, 220), (cx + 36, 650), (140, 170, 210), -1)
        cv2.ellipse(img, (cx, 275), (nail_w // 2, 32), 0, 0, 360, (205, 210, 242), -1)
        orig_lms[tip_idx] = [float(cx), 220.0]
        orig_lms[dip_idx] = [float(cx), 375.0]
    cv2.imwrite(str(path), img)
    return orig_lms


def test_draw_debug_and_evaluate_scripts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    photo_path = tmp_path / "p1_left_fingers.png"
    orig_lms = _write_synthetic_photo(photo_path)

    def fake_hand_warp(bgr, homography, px_per_mm, selected_hand, photo_type, settings):
        warped_pts = cv2.perspectiveTransform(
            orig_lms.reshape(-1, 1, 2), homography
        ).reshape(-1, 2)
        margin_px = settings.hand_roi_margin_mm * px_per_mm
        min_x = float(np.min(warped_pts[:, 0]) - margin_px)
        max_x = float(np.max(warped_pts[:, 0]) + margin_px)
        min_y = float(np.min(warped_pts[:, 1]) - margin_px)
        max_y = float(np.max(warped_pts[:, 1]) + margin_px)
        t = np.array([[1.0, 0.0, -min_x], [0.0, 1.0, -min_y], [0.0, 0.0, 1.0]], dtype=np.float64)
        roi_bgr = cv2.warpPerspective(
            bgr,
            t @ homography,
            (int(round(max_x - min_x)), int(round(max_y - min_y))),
            borderMode=cv2.BORDER_REPLICATE,
        )
        return HandLandmarksResult(
            detected=True,
            roi_bgr=roi_bgr,
            roi_landmarks=warped_pts - np.array([min_x, min_y], dtype=np.float32),
            orig_landmarks=orig_lms,
            landmark_scores=np.full(21, 0.95, dtype=np.float32),
            roi_offset_xy=(min_x, min_y),
        )

    monkeypatch.setattr("app.services.pipeline.detect_hand_and_warp_roi", fake_hand_warp)

    debug_out = tmp_path / "debug_overlay.png"
    saved = generate_debug_overlay(photo_path, "left", "fingers", output_path=debug_out)
    assert saved.exists() and saved.stat().st_size > 1000

    gt_csv = tmp_path / "ground_truth.csv"
    with gt_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["participant_id", "hand", "finger", "caliper_mm", "photo_file"])
        w.writerow(["p1", "left", "index", "10.0", photo_path.name])
        w.writerow(["p1", "left", "middle", "11.0", photo_path.name])
        w.writerow(["p1", "left", "ring", "9.2", photo_path.name])
        w.writerow(["p1", "left", "little", "7.6", photo_path.name])

    out_dir = tmp_path / "eval_out"
    rows, summary = run_evaluation(gt_csv, tmp_path, out_dir, settings=get_settings())
    assert len(rows) == 4
    assert summary["overall"]["count_measured"] == 4
    assert (out_dir / "evaluation_results.csv").exists()
    assert (out_dir / "evaluation_summary.csv").exists()
    assert (out_dir / "evaluation_error_chart.png").exists()


def test_fit_calibration_participant_split_and_write_flag(tmp_path: Path) -> None:
    # True relationship: caliper = 1.08 * raw + 0.25 across 4 participants
    samples = [
        ("p1", 10.0, 11.05),
        ("p1", 8.0, 8.89),
        ("p2", 12.0, 13.21),
        ("p2", 7.0, 7.81),
        ("p3", 9.0, 9.97),
        ("p3", 11.0, 12.13),
        ("p4", 6.0, 6.73),
        ("p4", 10.5, 11.59),
    ]
    summary = fit_and_evaluate_calibration(samples)
    assert set(summary.train_participants) == {"p1", "p2"}
    assert set(summary.test_participants) == {"p3", "p4"}
    assert set(summary.train_participants).isdisjoint(summary.test_participants)
    assert summary.slope == pytest.approx(1.08, abs=0.01)
    assert summary.intercept == pytest.approx(0.25, abs=0.05)
    assert summary.test_mae_after_mm < 0.05

    cal_path = tmp_path / "calibration.json"
    write_calibration_file(cal_path, summary)
    loaded = json.loads(cal_path.read_text(encoding="utf-8"))
    assert loaded["slope"] == summary.slope
    assert loaded["intercept"] == summary.intercept
    assert loaded["fitted_on"]["test_participants"] == ["p3", "p4"]
