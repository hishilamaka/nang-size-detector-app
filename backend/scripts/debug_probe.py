"""Diagnostic probe for reference note candidates and 4-rotation hand landmark detection."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import cv2
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import mediapipe as mp
import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.services.image_io import decode_and_normalize
from app.services.note_detector import detect_reference_note, load_note_spec


def _resolve_image_path(raw_path: Path) -> Path:
    if raw_path.exists():
        return raw_path
    repo_candidate = REPO_ROOT / raw_path
    if repo_candidate.exists():
        return repo_candidate
    backend_candidate = BACKEND_ROOT / raw_path
    if backend_candidate.exists():
        return backend_candidate
    raise FileNotFoundError(f"Image not found: {raw_path}")


def run_probe(image_path: Path, out_dir: Path) -> None:
    """Inspect note candidate masks and 4-rotation MediaPipe hand detection on one image."""
    resolved = _resolve_image_path(image_path)
    settings = get_settings()
    spec = load_note_spec(settings)
    expected_ratio = spec.long_side_mm / spec.short_side_mm

    decoded = decode_and_normalize(resolved.read_bytes(), max_long_side_px=1600)
    img = decoded.bgr
    img_h, img_w = img.shape[:2]
    print(f"image size: {img_w} x {img_h}")

    gray = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    sat = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 1]
    otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    sat_otsu = cv2.threshold(sat, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
    masks = {
        "canny": cv2.Canny(gray, 30, 100),
        "otsu": otsu,
        "otsu_inv": 255 - otsu,
        "saturation": sat_otsu,
        "saturation_inv": 255 - sat_otsu,
    }

    cands: list[tuple[str, float, float, float, np.ndarray]] = []
    kernel = np.ones((9, 9), np.uint8)
    for name, mask in masks.items():
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        cnts, _ = cv2.findContours(closed, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in cnts:
            area = cv2.contourArea(contour)
            frac = area / float(img_w * img_h)
            if not 0.02 < frac < 0.50:
                continue
            rect = cv2.minAreaRect(contour)
            rw, rh = rect[1]
            if min(rw, rh) < 1.0:
                continue
            rectangularity = area / float(rw * rh)
            ratio = max(rw, rh) / min(rw, rh)
            cands.append((name, frac, rectangularity, ratio, cv2.boxPoints(rect)))

    good = sorted(
        [c for c in cands if c[2] > 0.80],
        key=lambda c: abs(c[3] - expected_ratio),
    )
    print(
        f"{len(cands)} candidates, {len(good)} rectangular; "
        f"expected ratio {expected_ratio:.2f}"
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_note = img.copy()
    for name, frac, rect_score, ratio, box in good[:3]:
        print(f"{name}: area {frac:.1%}, rectangularity {rect_score:.2f}, ratio {ratio:.2f}")
        cv2.polylines(out_note, [box.astype(int)], True, (0, 0, 255), 3)

    det = detect_reference_note(img, settings, spec=spec)
    if det.found and det.corners is not None:
        print(
            f"detect_reference_note: FOUND (aspect_err={det.note_aspect_error_pct:.2f}%, "
            f"px_per_mm={det.px_per_mm})"
        )
        cv2.polylines(out_note, [det.corners.astype(int)], True, (0, 255, 0), 3)
    else:
        print(f"detect_reference_note: FAILED ({det.reason_code}): {det.message}")

    note_out_path = out_dir / "probe_note.jpg"
    cv2.imwrite(str(note_out_path), out_note)
    print(f"saved: {note_out_path}")

    if not settings.model_path.exists():
        print(f"MediaPipe model missing at {settings.model_path}; skipping hand probe.")
        return

    opts = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(settings.model_path)),
        num_hands=1,
        min_hand_detection_confidence=0.2,
        min_hand_presence_confidence=0.2,
    )
    landmarker = vision.HandLandmarker.create_from_options(opts)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    for k in range(4):
        rotated = np.ascontiguousarray(np.rot90(rgb, k))
        res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rotated))
        print(f"rotation {k * 90}: {len(res.hand_landmarks)} hand(s) found")
        if res.hand_landmarks:
            vis = cv2.cvtColor(rotated, cv2.COLOR_RGB2BGR)
            for pt in res.hand_landmarks[0]:
                cv2.circle(
                    vis,
                    (int(pt.x * vis.shape[1]), int(pt.y * vis.shape[0])),
                    6,
                    (0, 255, 0),
                    -1,
                )
            hand_out_path = out_dir / f"probe_hand_rot{k * 90}.jpg"
            cv2.imwrite(str(hand_out_path), vis)
            print(f"saved: {hand_out_path}")


def main() -> int:
    """CLI entrypoint for debug_probe.py."""
    parser = argparse.ArgumentParser(
        description="Probe note candidate masks and 4-rotation hand detection on a photo."
    )
    parser.add_argument("image", type=Path, help="Path to input JPEG/PNG photo.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "data" / "debug",
        help="Directory for probe output images (defaults to data/debug).",
    )
    args = parser.parse_args()
    run_probe(args.image, args.out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
