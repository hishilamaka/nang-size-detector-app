"""Exhaustive tests for press-on nail size chart matching rules."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.services.size_matcher import load_size_chart, match_size


def test_exact_matches_for_all_12_sizes_including_zero() -> None:
    settings = Settings()
    chart = load_size_chart(settings)
    assert len(chart) == 12

    for entry in chart:
        res = match_size(entry.width_mm, chart, settings)
        assert res.size == entry.label
        assert res.size is not None  # Never fail truthiness on "0"
        assert res.between_sizes is False
        assert res.out_of_range is None
        assert res.needs_review is False


def test_section_4_example_values_are_consistent() -> None:
    settings = Settings()
    chart = load_size_chart(settings)

    thumb = match_size(12.1, chart, settings)
    assert thumb.size == "1"
    assert thumb.between_sizes is False

    index = match_size(10.2, chart, settings)
    assert index.size == "4"
    assert index.between_sizes is False

    little = match_size(7.5, chart, settings)
    assert little.size == "8"
    assert little.alt_size == "9"
    assert little.between_sizes is True


def test_every_neighbor_boundary_half_mm_and_one_mm_steps() -> None:
    settings = Settings()
    chart = load_size_chart(settings)

    for i in range(len(chart) - 1):
        wider = chart[i]
        narrower = chart[i + 1]
        step = wider.width_mm - narrower.width_mm
        midpoint = 0.5 * (wider.width_mm + narrower.width_mm)
        expected_margin = min(0.3, 0.25 * step)

        # Exact tie at midpoint recommends wider size and sets alt_size to narrower
        tie_res = match_size(midpoint, chart, settings)
        assert tie_res.between_sizes is True
        assert tie_res.size == wider.label
        assert tie_res.alt_size == narrower.label

        # Just inside margin on the narrower side still recommends wider size
        inside_res = match_size(midpoint - expected_margin + 0.01, chart, settings)
        assert inside_res.between_sizes is True
        assert inside_res.size == wider.label
        assert inside_res.alt_size == narrower.label

        # Outside margin on narrower side resolves to narrower size cleanly
        outside_narrow = match_size(midpoint - expected_margin - 0.02, chart, settings)
        assert outside_narrow.between_sizes is False
        assert outside_narrow.size == narrower.label


def test_end_margins_and_out_of_range_responses() -> None:
    settings = Settings()
    chart = load_size_chart(settings)

    # Just inside 0.5 mm wider than size "0" (13.0 mm)
    near_top = match_size(13.49, chart, settings)
    assert near_top.size == "0"
    assert near_top.out_of_range is None
    assert near_top.needs_review is True

    # Beyond 0.5 mm wider than size "0"
    above = match_size(13.51, chart, settings)
    assert above.size is None
    assert above.out_of_range == "above_largest"
    assert above.alt_size == "0"
    assert "13 mm" in above.message

    # Just inside 0.5 mm narrower than size "11" (6.0 mm)
    near_bottom = match_size(5.51, chart, settings)
    assert near_bottom.size == "11"
    assert near_bottom.out_of_range is None
    assert near_bottom.needs_review is True

    # Beyond 0.5 mm narrower than size "11"
    below = match_size(5.49, chart, settings)
    assert below.size is None
    assert below.out_of_range == "below_smallest"
    assert below.alt_size == "11"
    assert "6 mm" in below.message


@pytest.mark.parametrize("bad_width", [13.5001, 5.4999])
def test_strict_out_of_range_boundaries(bad_width: float) -> None:
    settings = Settings()
    chart = load_size_chart(settings)
    res = match_size(bad_width, chart, settings)
    assert res.size is None
    assert res.out_of_range is not None
