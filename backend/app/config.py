"""Application configuration loaded from environment variables and JSON data files."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed application settings configurable via environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment & server
    app_env: str = Field(default="prod", alias="APP_ENV")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    allowed_origins: str = Field(
        default="http://localhost:8081,http://localhost:19006,http://localhost:3000",
        alias="ALLOWED_ORIGINS",
    )
    max_upload_mb: int = Field(default=10, alias="MAX_UPLOAD_MB")
    rate_limit: str = Field(default="30/minute", alias="RATE_LIMIT")

    # Image normalization
    image_max_long_side_px: int = Field(default=3000, alias="IMAGE_MAX_LONG_SIDE_PX")

    # Quality thresholds
    blur_min_laplacian_var: float = Field(default=80.0, alias="BLUR_MIN_LAPLACIAN_VAR")
    brightness_min: float = Field(default=60.0, alias="BRIGHTNESS_MIN")
    brightness_max: float = Field(default=200.0, alias="BRIGHTNESS_MAX")
    glare_pixel_threshold: int = Field(default=250, alias="GLARE_PIXEL_THRESHOLD")
    glare_max_fraction: float = Field(default=0.02, alias="GLARE_MAX_FRACTION")

    # Reference note detection
    note_area_min_fraction: float = Field(default=0.03, alias="NOTE_AREA_MIN_FRACTION")
    note_area_max_fraction: float = Field(default=0.40, alias="NOTE_AREA_MAX_FRACTION")
    note_border_margin_px: int = Field(default=4, alias="NOTE_BORDER_MARGIN_PX")
    target_px_per_mm: float = Field(default=10.0, alias="TARGET_PX_PER_MM")

    # Hand landmark detection
    hand_min_detection_confidence: float = Field(
        default=0.5, alias="HAND_MIN_DETECTION_CONFIDENCE"
    )
    hand_min_presence_confidence: float = Field(
        default=0.5, alias="HAND_MIN_PRESENCE_CONFIDENCE"
    )
    hand_roi_margin_mm: float = Field(default=30.0, alias="HAND_ROI_MARGIN_MM")
    hand_roi_max_width_mm: float = Field(default=400.0, alias="HAND_ROI_MAX_WIDTH_MM")
    hand_roi_max_height_mm: float = Field(default=300.0, alias="HAND_ROI_MAX_HEIGHT_MM")

    # Nail segmentation
    nail_center_offset_ratio: float = Field(
        default=0.35, alias="NAIL_CENTER_OFFSET_RATIO"
    )
    nail_crop_half_width_mm: float = Field(default=20.0, alias="NAIL_CROP_HALF_WIDTH_MM")
    grabcut_iterations: int = Field(default=5, alias="GRABCUT_ITERATIONS")
    nail_min_solidity: float = Field(default=0.85, alias="NAIL_MIN_SOLIDITY")
    nail_min_area_mm2: float = Field(default=15.0, alias="NAIL_MIN_AREA_MM2")
    nail_max_area_mm2: float = Field(default=450.0, alias="NAIL_MAX_AREA_MM2")

    # Measurement & confidence
    nail_width_percentile: float = Field(default=95.0, alias="NAIL_WIDTH_PERCENTILE")
    nail_min_width_mm: float = Field(default=4.0, alias="NAIL_MIN_WIDTH_MM")
    nail_max_width_mm: float = Field(default=25.0, alias="NAIL_MAX_WIDTH_MM")
    min_confidence_threshold: float = Field(
        default=0.55, alias="MIN_CONFIDENCE_THRESHOLD"
    )

    # Size matching
    between_sizes_max_margin_mm: float = Field(
        default=0.3, alias="BETWEEN_SIZES_MAX_MARGIN_MM"
    )
    between_sizes_step_fraction: float = Field(
        default=0.25, alias="BETWEEN_SIZES_STEP_FRACTION"
    )
    out_of_range_margin_mm: float = Field(default=0.5, alias="OUT_OF_RANGE_MARGIN_MM")

    # Optional manual tap-to-mark fallback feature flag
    enable_manual_fallback: bool = Field(default=False, alias="ENABLE_MANUAL_FALLBACK")

    # File paths
    size_chart_path: Path = Field(default=DATA_DIR / "size_chart.json")
    note_spec_path: Path = Field(default=DATA_DIR / "note_spec.json")
    calibration_path: Path = Field(default=DATA_DIR / "calibration.json")
    model_path: Path = Field(default=APP_DIR / "models" / "hand_landmarker.task")
    session_log_path: Path = Field(default=REPO_ROOT / "data" / "session_log.jsonl")
    debug_output_dir: Path = Field(default=REPO_ROOT / "data" / "debug")

    @property
    def max_upload_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024

    @property
    def is_dev(self) -> bool:
        """Return True only when APP_ENV is explicitly set to dev."""
        return self.app_env.strip().lower() == "dev"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins, ignoring blanks."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()


def load_json_data(path: Path) -> Any:
    """Load and parse a UTF-8 JSON file from disk."""
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)
