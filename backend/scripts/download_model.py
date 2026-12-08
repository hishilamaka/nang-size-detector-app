"""Download the official MediaPipe HandLandmarker task model into app/models/."""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
)
DEFAULT_DEST = (
    Path(__file__).resolve().parent.parent / "app" / "models" / "hand_landmarker.task"
)


def download_model(dest: Path = DEFAULT_DEST, force: bool = False) -> Path:
    """Download hand_landmarker.task if missing or when force=True."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        print(f"Model already exists at {dest} ({dest.stat().st_size:,} bytes).")
        return dest

    print(f"Downloading HandLandmarker model from:\n  {MODEL_URL}")
    tmp_path = dest.with_suffix(".task.tmp")
    urllib.request.urlretrieve(MODEL_URL, tmp_path)  # noqa: S310 - fixed official HTTPS URL

    size = tmp_path.stat().st_size
    if size < 100_000:
        tmp_path.unlink(missing_ok=True)
        raise RuntimeError(f"Downloaded file unexpectedly small ({size} bytes).")

    tmp_path.replace(dest)
    sha256 = hashlib.sha256(dest.read_bytes()).hexdigest()[:16]
    print(f"Saved {dest} ({size:,} bytes, sha256 prefix {sha256}).")
    return dest


def main() -> int:
    """CLI entrypoint for downloading the MediaPipe hand landmarker model."""
    parser = argparse.ArgumentParser(description="Download hand_landmarker.task model.")
    parser.add_argument("--force", action="store_true", help="Re-download even if present.")
    args = parser.parse_args()
    try:
        download_model(force=args.force)
    except Exception as exc:
        print(f"Download failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
