"""Privacy-preserving JSON-lines session logger (no photos, IPs, names, or device IDs)."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from app.schemas import FingerMeasurement, HandSide, PhotoType, RetakeReasonCode, SizeAdjustment


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=True) + "\n")


def log_measure_event(
    log_path: Path,
    request_id: str,
    hand: HandSide,
    photo_type: PhotoType,
    status: str,
    reason_code: RetakeReasonCode | None = None,
    fingers: list[FingerMeasurement] | None = None,
) -> None:
    """Append a measurement outcome record containing only allowed metadata fields."""
    widths: dict[str, float] = {}
    sizes: dict[str, str | None] = {}
    if fingers:
        for item in fingers:
            widths[item.finger] = item.width_mm
            sizes[item.finger] = (
                f"{item.size}/{item.alt_size}"
                if item.between_sizes and item.size is not None and item.alt_size is not None
                else item.size
            )

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "hand": hand,
        "photo_type": photo_type,
        "status": status,
        "reason_code": reason_code,
        "widths": widths,
        "sizes": sizes,
        "adjustments": [],
    }
    _append_jsonl(log_path, record)


def log_feedback_event(
    log_path: Path,
    request_id: str,
    adjustments: list[SizeAdjustment],
) -> None:
    """Append user size adjustments to the session log."""
    first_hand = adjustments[0].hand if adjustments else None
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "hand": first_hand,
        "photo_type": None,
        "status": "feedback",
        "reason_code": None,
        "widths": {},
        "sizes": {},
        "adjustments": [
            {
                "finger": adj.finger,
                "hand": adj.hand,
                "from": adj.from_size,
                "to": adj.to_size,
            }
            for adj in adjustments
        ],
    }
    _append_jsonl(log_path, record)
