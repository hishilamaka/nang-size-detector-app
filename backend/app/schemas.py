"""Pydantic request and response schemas for the Nang Size Detector API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HandSide = Literal["left", "right"]
PhotoType = Literal["fingers", "thumb"]
FingerName = Literal["thumb", "index", "middle", "ring", "little"]
OutOfRangeDirection = Literal["above_largest", "below_smallest"]
RetakeReasonCode = Literal[
    "NOTE_NOT_FOUND",
    "NOTE_PARTIAL",
    "NOTE_DISTORTED",
    "HAND_NOT_FOUND",
    "FINGERS_MISSING",
    "IMAGE_BLURRY",
    "TOO_DARK",
    "TOO_BRIGHT",
    "GLARE",
]


class HealthResponse(BaseModel):
    """Response for GET /api/v1/health."""

    status: Literal["ok"] = "ok"
    version: str


class SizeChartEntry(BaseModel):
    """A single size entry in the press-on nail chart."""

    label: str
    width_mm: float


class BetweenRuleInfo(BaseModel):
    """Documents the between-size recommendation rule exposed by /size-chart."""

    formula: str
    max_margin_mm: float
    step_fraction: float
    out_of_range_margin_mm: float
    tie_breaker: str = "wider"
    between_sizes_recommendation: str = "wider"


class SizeChartResponse(BaseModel):
    """Response for GET /api/v1/size-chart."""

    sizes: list[SizeChartEntry]
    between_rule: BetweenRuleInfo


class ScaleInfo(BaseModel):
    """Computed pixel-to-millimeter scale and perspective verification error."""

    px_per_mm: float
    note_aspect_error_pct: float


class FingerMeasurement(BaseModel):
    """Measurement and size match result for a single finger."""

    finger: FingerName
    raw_width_mm: float
    width_mm: float
    size: str | None
    alt_size: str | None = None
    between_sizes: bool = False
    out_of_range: OutOfRangeDirection | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review: bool = False


class QualityMetrics(BaseModel):
    """Image quality and detection diagnostics."""

    blur_score: float
    brightness: float
    glare_pct: float
    note_visible: bool
    hand_detected: bool


class MeasureSuccessResponse(BaseModel):
    """Response for POST /api/v1/measure when measurement succeeds."""

    status: Literal["ok"] = "ok"
    request_id: str
    hand: HandSide
    photo_type: PhotoType
    scale: ScaleInfo
    fingers: list[FingerMeasurement]
    quality: QualityMetrics
    warnings: list[str] = Field(default_factory=list)
    message: str = ""


class MeasureRetakeResponse(BaseModel):
    """Response for POST /api/v1/measure when the photo is unusable."""

    status: Literal["retake"] = "retake"
    request_id: str
    reason_code: RetakeReasonCode
    message: str


class SizeAdjustment(BaseModel):
    """A single user-adjusted size change."""

    model_config = ConfigDict(populate_by_name=True)

    finger: FingerName
    hand: HandSide
    from_size: str = Field(alias="from")
    to_size: str = Field(alias="to")


class FeedbackRequest(BaseModel):
    """Request body for POST /api/v1/feedback."""

    request_id: str = Field(min_length=1, max_length=128)
    adjustments: list[SizeAdjustment] = Field(min_length=1, max_length=10)


class ManualNailPoints(BaseModel):
    """Two edge points (in normalized 0-1 or pixel coordinates) for manual fallback."""

    finger: FingerName
    p1: tuple[float, float]
    p2: tuple[float, float]
