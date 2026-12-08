"""In-memory image decoding, MIME/content verification, EXIF normalization, and resizing."""

from __future__ import annotations

import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_PIL_FORMATS = {"JPEG", "PNG"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/jpg", "image/png"}


class InvalidImageError(ValueError):
    """Raised when uploaded bytes are not a valid JPEG or PNG image."""


@dataclass(frozen=True)
class DecodedImage:
    """Normalized BGR image kept strictly in memory with its resize scale factor."""

    bgr: np.ndarray
    scale_factor: float
    original_width: int
    original_height: int
    image_format: str


def decode_and_normalize(
    raw_bytes: bytes,
    max_long_side_px: int = 3000,
) -> DecodedImage:
    """Decode JPEG/PNG bytes in memory, apply EXIF orientation, convert to BGR, and cap long side.

    Never writes image bytes to disk and never trusts file extensions.
    """
    if not raw_bytes:
        raise InvalidImageError("Empty image payload.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as pil_img:
            fmt = (pil_img.format or "").upper()
            if fmt not in ALLOWED_PIL_FORMATS:
                raise InvalidImageError(f"Unsupported image format: {fmt or 'unknown'}.")
            pil_img.load()
            transposed = ImageOps.exif_transpose(pil_img)
            rgb = transposed.convert("RGB")
            rgb_arr = np.asarray(rgb, dtype=np.uint8)
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise InvalidImageError("Uploaded file could not be decoded as JPEG or PNG.") from exc

    if rgb_arr.ndim != 3 or rgb_arr.shape[2] != 3 or rgb_arr.size == 0:
        raise InvalidImageError("Decoded image has invalid dimensions.")

    bgr = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)
    orig_h, orig_w = bgr.shape[:2]
    long_side = max(orig_h, orig_w)

    if long_side > max_long_side_px:
        scale_factor = max_long_side_px / float(long_side)
        new_w = max(1, int(round(orig_w * scale_factor)))
        new_h = max(1, int(round(orig_h * scale_factor)))
        bgr = cv2.resize(bgr, (new_w, new_h), interpolation=cv2.INTER_AREA)
    else:
        scale_factor = 1.0

    return DecodedImage(
        bgr=bgr,
        scale_factor=scale_factor,
        original_width=orig_w,
        original_height=orig_h,
        image_format=fmt,
    )
