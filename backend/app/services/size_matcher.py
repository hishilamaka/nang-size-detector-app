"""Press-on nail size chart matching with between-size and out-of-range rules."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings, load_json_data
from app.schemas import OutOfRangeDirection, SizeChartEntry


@dataclass(frozen=True)
class SizeMatchResult:
    """Result of matching a corrected nail width (mm) to size_chart.json."""

    size: str | None
    alt_size: str | None = None
    between_sizes: bool = False
    out_of_range: OutOfRangeDirection | None = None
    needs_review: bool = False
    message: str = ""


def load_size_chart(settings: Settings) -> list[SizeChartEntry]:
    """Load size chart sorted widest-first (descending width_mm)."""
    raw = load_json_data(settings.size_chart_path)
    entries = [SizeChartEntry(**row) for row in raw]
    return sorted(entries, key=lambda e: e.width_mm, reverse=True)


def match_size(
    width_mm: float,
    chart: list[SizeChartEntry],
    settings: Settings,
) -> SizeMatchResult:
    """Match a calibrated nail width in mm to the size chart.

    Note: size "0" is a valid string label; never use truthiness checks on labels.
    """
    if not chart:
        raise ValueError("Size chart cannot be empty.")

    widest = chart[0]
    narrowest = chart[-1]
    end_margin = settings.out_of_range_margin_mm

    # Out-of-range beyond the end margin (> 0.5 mm wider than size 0 or narrower than size 11)
    if width_mm > widest.width_mm + end_margin:
        return SizeMatchResult(
            size=None,
            alt_size=widest.label,
            between_sizes=False,
            out_of_range="above_largest",
            needs_review=True,
            message=(
                f"Wider than our largest size ({widest.width_mm:.0f} mm). "
                "Please contact us for a custom fit."
            ),
        )

    if width_mm < narrowest.width_mm - end_margin:
        return SizeMatchResult(
            size=None,
            alt_size=narrowest.label,
            between_sizes=False,
            out_of_range="below_smallest",
            needs_review=True,
            message=(
                f"Narrower than our smallest size ({narrowest.width_mm:.0f} mm). "
                "Please contact us for a custom fit."
            ),
        )

    # Within 0.5 mm beyond either end: return the end size and flag needs_review
    if width_mm > widest.width_mm:
        return SizeMatchResult(size=widest.label, needs_review=True)

    if width_mm < narrowest.width_mm:
        return SizeMatchResult(size=narrowest.label, needs_review=True)

    # Check neighboring boundaries for between-size cases.
    # Boundary between wider_entry and narrower_entry is their midpoint;
    # margin = min(max_margin_mm, step_fraction * step_between_neighbors).
    for idx in range(len(chart) - 1):
        wider = chart[idx]
        narrower = chart[idx + 1]
        step = wider.width_mm - narrower.width_mm
        midpoint = 0.5 * (wider.width_mm + narrower.width_mm)
        margin = min(
            settings.between_sizes_max_margin_mm,
            settings.between_sizes_step_fraction * step,
        )
        if abs(width_mm - midpoint) <= margin + 1e-9:
            return SizeMatchResult(
                size=wider.label,
                alt_size=narrower.label,
                between_sizes=True,
                needs_review=False,
            )

    # Otherwise select nearest size; exact ties resolve to the wider size (earlier in sorted chart).
    best_entry = min(chart, key=lambda entry: abs(entry.width_mm - width_mm))
    return SizeMatchResult(size=best_entry.label)
