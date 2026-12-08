"""Fit linear width calibration on half of participants and evaluate on the other half."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import REPO_ROOT, Settings, get_settings
from app.schemas import HandSide, MeasureSuccessResponse, PhotoType
from app.services.pipeline import run_measurement_pipeline


@dataclass(frozen=True)
class CalibrationFitSummary:
    """Result of participant-split linear calibration regression."""

    slope: float
    intercept: float
    train_participants: list[str]
    test_participants: list[str]
    train_mae_before_mm: float
    train_mae_after_mm: float
    test_mae_before_mm: float
    test_mae_after_mm: float


def fit_and_evaluate_calibration(
    samples: list[tuple[str, float, float]],
) -> CalibrationFitSummary:
    """Fit slope & intercept on half the participants (by participant_id) and test on the other half.

    Each item in `samples` is (participant_id, raw_width_mm, caliper_mm).
    """
    participants = sorted({p for p, _, _ in samples})
    if len(participants) < 2:
        raise ValueError("Need at least 2 distinct participants to perform a participant split.")

    split_idx = len(participants) // 2
    train_ids = participants[:split_idx]
    test_ids = participants[split_idx:]
    train_set = set(train_ids)

    train_raw = np.array([r for p, r, _ in samples if p in train_set], dtype=np.float64)
    train_gt = np.array([g for p, _, g in samples if p in train_set], dtype=np.float64)
    test_raw = np.array([r for p, r, _ in samples if p not in train_set], dtype=np.float64)
    test_gt = np.array([g for p, _, g in samples if p not in train_set], dtype=np.float64)

    if np.ptp(train_raw) < 1e-6:
        slope, intercept = 1.0, float(np.mean(train_gt - train_raw))
    else:
        slope_arr, intercept_arr = np.polyfit(train_raw, train_gt, 1)
        slope = float(slope_arr)
        intercept = float(intercept_arr)

    train_pred = slope * train_raw + intercept
    test_pred = slope * test_raw + intercept

    return CalibrationFitSummary(
        slope=round(slope, 6),
        intercept=round(intercept, 6),
        train_participants=train_ids,
        test_participants=test_ids,
        train_mae_before_mm=round(float(np.mean(np.abs(train_raw - train_gt))), 4),
        train_mae_after_mm=round(float(np.mean(np.abs(train_pred - train_gt))), 4),
        test_mae_before_mm=round(float(np.mean(np.abs(test_raw - test_gt))), 4),
        test_mae_after_mm=round(float(np.mean(np.abs(test_pred - test_gt))), 4),
    )


def collect_raw_samples_from_csv(
    csv_path: Path,
    photos_dir: Path,
    settings: Settings,
) -> list[tuple[str, float, float]]:
    """Run the measurement pipeline to collect raw (uncalibrated) widths paired with caliper truth."""
    cache: dict[tuple[str, HandSide, PhotoType], MeasureSuccessResponse | None] = {}
    samples: list[tuple[str, float, float]] = []

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            participant_id = row["participant_id"].strip()
            hand = row["hand"].strip().lower()  # type: ignore[assignment]
            finger = row["finger"].strip().lower()
            caliper_mm = float(row["caliper_mm"])
            photo_file = row["photo_file"].strip()
            photo_type: PhotoType = "thumb" if finger == "thumb" else "fingers"

            key = (photo_file, hand, photo_type)
            if key not in cache:
                img_path = Path(photo_file)
                if not img_path.is_absolute():
                    img_path = photos_dir / photo_file
                artifacts = run_measurement_pipeline(
                    raw_bytes=img_path.read_bytes(),
                    hand=hand,
                    photo_type=photo_type,
                    settings=settings,
                    save_debug=False,
                )
                cache[key] = (
                    artifacts.response
                    if isinstance(artifacts.response, MeasureSuccessResponse)
                    else None
                )
            resp = cache[key]
            if resp is None:
                continue
            item = next((f for f in resp.fingers if f.finger == finger), None)
            if item is not None:
                samples.append((participant_id, item.raw_width_mm, caliper_mm))

    return samples


def write_calibration_file(
    path: Path,
    summary: CalibrationFitSummary,
) -> None:
    """Persist fitted slope and intercept to calibration.json."""
    payload = {
        "slope": summary.slope,
        "intercept": summary.intercept,
        "per_finger_overrides": {},
        "fitted_on": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "train_participants": summary.train_participants,
            "test_participants": summary.test_participants,
            "test_mae_mm": summary.test_mae_after_mm,
        },
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    """CLI entrypoint for fit_calibration.py."""
    default_eval = REPO_ROOT / "data" / "evaluation"
    settings = get_settings()

    parser = argparse.ArgumentParser(
        description="Fit linear calibration using a participant-level 50/50 split."
    )
    parser.add_argument("--csv", type=Path, default=default_eval / "ground_truth.csv")
    parser.add_argument("--photos-dir", type=Path, default=default_eval)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write fitted slope and intercept to app/data/calibration.json.",
    )
    args = parser.parse_args()

    if not args.csv.exists():
        print(f"Ground truth CSV not found: {args.csv}", file=sys.stderr)
        return 1

    samples = collect_raw_samples_from_csv(args.csv, args.photos_dir, settings)
    summary = fit_and_evaluate_calibration(samples)

    print(f"Train participants ({len(summary.train_participants)}): {summary.train_participants}")
    print(f"Test participants  ({len(summary.test_participants)}): {summary.test_participants}")
    print(f"Fitted: slope={summary.slope}, intercept={summary.intercept}")
    print(
        f"Held-out MAE: before={summary.test_mae_before_mm:.3f} mm -> "
        f"after={summary.test_mae_after_mm:.3f} mm"
    )

    if args.write:
        write_calibration_file(settings.calibration_path, summary)
        print(f"Wrote updated calibration to {settings.calibration_path}")
    else:
        print("Dry run complete. Pass --write to update calibration.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
