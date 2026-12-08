"""FastAPI routes for /api/v1."""

import uuid

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import ValidationError

from app.config import get_settings, load_json_data
from app.limiter import limiter
from app.schemas import (
    BetweenRuleInfo,
    FeedbackRequest,
    HandSide,
    HealthResponse,
    MeasureRetakeResponse,
    MeasureSuccessResponse,
    PhotoType,
    SizeChartEntry,
    SizeChartResponse,
)
from app.services.image_io import ALLOWED_CONTENT_TYPES, InvalidImageError
from app.services.pipeline import run_manual_points_measurement, run_measurement_pipeline
from app.services.session_log import log_feedback_event, log_measure_event

router = APIRouter(prefix="/api/v1")


async def _read_validated_upload(image: UploadFile, max_bytes: int) -> bytes:
    """Validate Content-Type and read upload bytes with strict size limit."""
    content_type = (image.content_type or "").lower().split(";")[0].strip()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=422,
            detail="Unsupported media type. Only image/jpeg and image/png are accepted.",
        )

    raw_bytes = await image.read(max_bytes + 1)
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail="Uploaded file exceeds the maximum allowed size.",
        )
    if not raw_bytes:
        raise HTTPException(status_code=422, detail="Uploaded image file is empty.")
    return raw_bytes


@router.get("/health", response_model=HealthResponse, tags=["system"])
@limiter.limit(lambda: get_settings().rate_limit)
async def health(request: Request) -> HealthResponse:
    """Return service health status and application version."""
    settings = get_settings()
    return HealthResponse(status="ok", version=settings.app_version)


@router.get("/size-chart", response_model=SizeChartResponse, tags=["sizing"])
@limiter.limit(lambda: get_settings().rate_limit)
async def get_size_chart(request: Request) -> SizeChartResponse:
    """Return the loaded press-on size chart and between-size rule."""
    settings = get_settings()
    raw_chart = load_json_data(settings.size_chart_path)
    sizes = [SizeChartEntry(**entry) for entry in raw_chart]
    rule = BetweenRuleInfo(
        formula=(
            f"margin = min({settings.between_sizes_max_margin_mm} mm, "
            f"{settings.between_sizes_step_fraction} x smaller adjacent step)"
        ),
        max_margin_mm=settings.between_sizes_max_margin_mm,
        step_fraction=settings.between_sizes_step_fraction,
        out_of_range_margin_mm=settings.out_of_range_margin_mm,
    )
    return SizeChartResponse(sizes=sizes, between_rule=rule)


@router.post(
    "/measure",
    response_model=MeasureSuccessResponse | MeasureRetakeResponse,
    tags=["measurement"],
)
@limiter.limit(lambda: get_settings().rate_limit)
async def measure_nails(
    request: Request,
    image: UploadFile = File(...),
    hand: HandSide = Form(...),
    photo_type: PhotoType = Form(...),
    debug: bool = Form(False),
) -> MeasureSuccessResponse | MeasureRetakeResponse:
    """Measure nail widths from an uploaded hand + Nepali Rs 5 note photo in memory."""
    settings = get_settings()
    raw_bytes = await _read_validated_upload(image, settings.max_upload_bytes)
    request_id = str(uuid.uuid4())

    try:
        artifacts = run_measurement_pipeline(
            raw_bytes=raw_bytes,
            hand=hand,
            photo_type=photo_type,
            settings=settings,
            request_id=request_id,
            save_debug=debug,
        )
    except InvalidImageError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    resp = artifacts.response
    if isinstance(resp, MeasureSuccessResponse):
        log_measure_event(
            settings.session_log_path,
            request_id=request_id,
            hand=hand,
            photo_type=photo_type,
            status="ok",
            fingers=resp.fingers,
        )
    else:
        log_measure_event(
            settings.session_log_path,
            request_id=request_id,
            hand=hand,
            photo_type=photo_type,
            status="retake",
            reason_code=resp.reason_code,
        )
    return resp


@router.post("/feedback", status_code=204, tags=["measurement"])
@limiter.limit(lambda: get_settings().rate_limit)
async def post_feedback(request: Request, body: FeedbackRequest) -> Response:
    """Record user size adjustments (no photos or PII) in the JSONL session log."""
    settings = get_settings()
    log_feedback_event(
        settings.session_log_path,
        request_id=body.request_id,
        adjustments=body.adjustments,
    )
    return Response(status_code=204)


@router.post(
    "/measure-manual",
    response_model=MeasureSuccessResponse | MeasureRetakeResponse,
    tags=["measurement"],
)
@limiter.limit(lambda: get_settings().rate_limit)
async def measure_nails_manual(
    request: Request,
    image: UploadFile = File(...),
    hand: HandSide = Form(...),
    photo_type: PhotoType = Form(...),
    points_json: str = Form(...),
) -> MeasureSuccessResponse | MeasureRetakeResponse:
    """Optional tap-to-mark fallback behind ENABLE_MANUAL_FALLBACK feature flag."""
    settings = get_settings()
    if not settings.enable_manual_fallback:
        raise HTTPException(status_code=404, detail="Manual fallback endpoint is disabled.")

    raw_bytes = await _read_validated_upload(image, settings.max_upload_bytes)
    try:
        return run_manual_points_measurement(
            raw_bytes=raw_bytes,
            hand=hand,
            photo_type=photo_type,
            points_json=points_json,
            settings=settings,
        )
    except (InvalidImageError, ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail="Invalid image or manual point coordinates.") from exc
