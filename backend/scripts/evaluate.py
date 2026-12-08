"""Evaluate measurement accuracy against ground_truth.csv (MAE, exact size %, within-1 size %)."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import REPO_ROOT, Settings, get_settings
from app.schemas import FingerName, HandSide, MeasureSuccessResponse, PhotoType
from app.services.pipeline import run_measurement_pipeline
from app.services.size_matcher import load_size_chart, match_size

ALL_FINGERS: tuple[FingerName, ...] = ("thumb", "index", "middle", "ring", "little")


@dataclass(frozen=True)
class EvaluationRow:
    """One evaluated nail measurement paired with caliper ground truth."""

    participant_id: str
    hand: HandSide
    finger: FingerName
    caliper_mm: float
    predicted_mm: float | None
    gt_size: str | None
    pred_size: str | None
    abs_error_mm: float | None
    exact_size_match: bool
    within_one_size: bool
    status: str


def _is_within_one_size(pred_size: str | None, gt_size: str | None) -> bool:
    if pred_size is None or gt_size is None:
        return False
    try:
        return abs(int(pred_size) - int(gt_size)) <= 1
    except ValueError:
        return False


def compute_summary_metrics(rows: list[EvaluationRow]) -> dict[str, dict[str, float | int]]:
    """Compute MAE (mm), % exact size, and % within one size overall and per finger."""
    summary: dict[str, dict[str, float | int]] = {}

    groups: list[tuple[str, list[EvaluationRow]]] = [("overall", rows)]
    for finger in ALL_FINGERS:
        f_rows = [r for r in rows if r.finger == finger]
        if f_rows:
            groups.append((finger, f_rows))

    for name, group in groups:
        valid = [r for r in group if r.abs_error_mm is not None]
        n_total = len(group)
        n_valid = len(valid)
        mae = float(np.mean([r.abs_error_mm for r in valid])) if valid else float("nan")
        exact_pct = (
            100.0 * sum(1 for r in valid if r.exact_size_match) / n_valid if n_valid else 0.0
        )
        within_one_pct = (
            100.0 * sum(1 for r in valid if r.within_one_size) / n_valid if n_valid else 0.0
        )
        summary[name] = {
            "count_total": n_total,
            "count_measured": n_valid,
            "mae_mm": round(mae, 3) if not np.isnan(mae) else -1.0,
            "exact_size_pct": round(exact_pct, 1),
            "within_one_size_pct": round(within_one_pct, 1),
        }
    return summary


def run_evaluation(
    csv_path: Path,
    photos_dir: Path,
    out_dir: Path,
    settings: Settings | None = None,
) -> tuple[list[EvaluationRow], dict[str, dict[str, float | int]]]:
    """Run the measurement pipeline over ground_truth.csv and save CSV + chart outputs."""
    cfg = settings or get_settings()
    chart = load_size_chart(cfg)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Cache pipeline runs per (photo_file, hand, photo_type)
    cache: dict[tuple[str, HandSide, PhotoType], MeasureSuccessResponse | None] = {}
    rows: list[EvaluationRow] = []

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw_row in reader:
            participant_id = raw_row["participant_id"].strip()
            hand = raw_row["hand"].strip().lower()  # type: ignore[assignment]
            finger = raw_row["finger"].strip().lower()  # type: ignore[assignment]
            caliper_mm = float(raw_row["caliper_mm"])
            photo_file = raw_row["photo_file"].strip()
            photo_type: PhotoType = "thumb" if finger == "thumb" else "fingers"

            gt_match = match_size(caliper_mm, chart, cfg)
            gt_size = gt_match.size

            cache_key = (photo_file, hand, photo_type)
            if cache_key not in cache:
                img_path = Path(photo_file)
                if not img_path.is_absolute():
                    img_path = photos_dir / photo_file
                artifacts = run_measurement_pipeline(
                    raw_bytes=img_path.read_bytes(),
                    hand=hand,
                    photo_type=photo_type,
                    settings=cfg,
                    save_debug=False,
                )
                cache[cache_key] = (
                    artifacts.response
                    if isinstance(artifacts.response, MeasureSuccessResponse)
                    else None
                )

            resp = cache[cache_key]
            pred_mm: float | None = None
            pred_size: str | None = None
            status = "retake"
            if resp is not None:
                match_finger = next((f for f in resp.fingers if f.finger == finger), None)
                if match_finger is not None:
                    pred_mm = match_finger.width_mm
                    pred_size = match_finger.size
                    status = "ok"

            abs_err = abs(pred_mm - caliper_mm) if pred_mm is not None else None
            exact = pred_size is not None and gt_size is not None and pred_size == gt_size
            within_one = _is_within_one_size(pred_size, gt_size)

            rows.append(
                EvaluationRow(
                    participant_id=participant_id,
                    hand=hand,
                    finger=finger,
                    caliper_mm=caliper_mm,
                    predicted_mm=pred_mm,
                    gt_size=gt_size,
                    pred_size=pred_size,
                    abs_error_mm=round(abs_err, 3) if abs_err is not None else None,
                    exact_size_match=exact,
                    within_one_size=within_one,
                    status=status,
                )
            )

    summary = compute_summary_metrics(rows)
    _save_evaluation_outputs(rows, summary, out_dir)
    return rows, summary


def _save_evaluation_outputs(
    rows: list[EvaluationRow],
    summary: dict[str, dict[str, float | int]],
    out_dir: Path,
) -> None:
    results_csv = out_dir / "evaluation_results.csv"
    with results_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "participant_id",
                "hand",
                "finger",
                "caliper_mm",
                "predicted_mm",
                "abs_error_mm",
                "gt_size",
                "pred_size",
                "exact_size_match",
                "within_one_size",
                "status",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r.participant_id,
                    r.hand,
                    r.finger,
                    r.caliper_mm,
                    r.predicted_mm,
                    r.abs_error_mm,
                    r.gt_size,
                    r.pred_size,
                    r.exact_size_match,
                    r.within_one_size,
                    r.status,
                ]
            )

    summary_csv = out_dir / "evaluation_summary.csv"
    with summary_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            ["group", "mae_mm", "exact_size_pct", "within_one_size_pct", "count_measured", "count_total"]
        )
        for group, metrics in summary.items():
            writer.writerow(
                [
                    group,
                    metrics["mae_mm"],
                    metrics["exact_size_pct"],
                    metrics["within_one_size_pct"],
                    metrics["count_measured"],
                    metrics["count_total"],
                ]
            )

    # Chart: MAE (mm) per finger and overall
    labels = list(summary.keys())
    maes = [max(0.0, float(summary[k]["mae_mm"])) for k in labels]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(labels, maes, color="#3C6186")
    ax.set_ylabel("Mean Absolute Error (mm)")
    ax.set_title("Nang Size Detector Evaluation: MAE by Finger")
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(out_dir / "evaluation_error_chart.png", dpi=150)
    plt.close(fig)


def main() -> int:
    """CLI entrypoint for evaluate.py."""
    default_eval = REPO_ROOT / "data" / "evaluation"
    parser = argparse.ArgumentParser(description="Evaluate nail sizing accuracy.")
    parser.add_argument("--csv", type=Path, default=default_eval / "ground_truth.csv")
    parser.add_argument("--photos-dir", type=Path, default=default_eval)
    parser.add_argument("--out-dir", type=Path, default=default_eval / "results")
    args = parser.parse_args()

    if not args.csv.exists():
        print(f"Ground truth CSV not found: {args.csv}", file=sys.stderr)
        return 1

    _, summary = run_evaluation(args.csv, args.photos_dir, args.out_dir)
    for group, metrics in summary.items():
        print(
            f"{group:8s} | MAE: {metrics['mae_mm']} mm | "
            f"Exact: {metrics['exact_size_pct']}% | Within-1: {metrics['within_one_size_pct']}% "
            f"({metrics['count_measured']}/{metrics['count_total']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
