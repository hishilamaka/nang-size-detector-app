"""Save a debug overlay with note outline, fingertip points, crop windows, and nail masks."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import cv2

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.schemas import HandSide, MeasureSuccessResponse, PhotoType
from app.services.pipeline import render_debug_overlay, run_measurement_pipeline


def generate_debug_overlay(
    image_path: Path,
    hand: HandSide,
    photo_type: PhotoType,
    output_path: Path | None = None,
) -> Path:
    """Run the measurement pipeline on an image file and save its visual debug overlay."""
    settings = get_settings()
    raw_bytes = image_path.read_bytes()
    artifacts = run_measurement_pipeline(
        raw_bytes=raw_bytes,
        hand=hand,
        photo_type=photo_type,
        settings=settings,
        save_debug=False,
    )
    overlay = render_debug_overlay(artifacts)
    if overlay is None:
        raise RuntimeError("Could not decode image to render debug overlay.")

    dest = output_path or (settings.debug_output_dir / f"{image_path.stem}_debug.png")
    dest.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(dest), overlay)

    resp = artifacts.response
    if isinstance(resp, MeasureSuccessResponse):
        summary = ", ".join(
            f"{f.finger}:{f.width_mm:.1f}mm->{f.size or 'OOR'}" for f in resp.fingers
        )
        print(f"OK (px_per_mm={resp.scale.px_per_mm:.2f}): {summary}")
    else:
        print(f"RETAKE ({resp.reason_code}): {resp.message}")
    print(f"Saved debug overlay to {dest}")
    return dest


def main() -> int:
    """CLI entrypoint for draw_debug.py."""
    parser = argparse.ArgumentParser(description="Draw measurement debug overlay for a photo.")
    parser.add_argument("--image", required=True, type=Path, help="Input JPEG/PNG photo.")
    parser.add_argument("--hand", choices=("left", "right"), default="left")
    parser.add_argument("--photo-type", choices=("fingers", "thumb"), default="fingers")
    parser.add_argument("--output", type=Path, default=None, help="Output PNG path.")
    args = parser.parse_args()

    generate_debug_overlay(args.image, args.hand, args.photo_type, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
