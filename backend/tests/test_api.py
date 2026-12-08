"""API tests via FastAPI TestClient covering validation, limits, retakes, and privacy."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.limiter import limiter
from app.main import app
from app.services.hand_landmarks import HandLandmarksResult


def _encode_png(bgr: np.ndarray) -> bytes:
    ok, buf = cv2.imencode(".png", bgr)
    assert ok
    return buf.tobytes()


def _make_synthetic_scene_with_note_and_nails() -> tuple[bytes, np.ndarray, np.ndarray]:
    """Build a crisp synthetic scene (1200x900) with a Rs 5 note and 4 upright nails."""
    img = np.full((900, 1200, 3), 175, dtype=np.uint8)
    # Add subtle background texture so Laplacian variance is high
    rng = np.random.default_rng(7)
    noise = rng.integers(-18, 19, size=img.shape, dtype=np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)

    # Note at 5 px/mm -> 600 x 350 px (120 x 70 mm)
    cv2.rectangle(img, (60, 260), (660, 610), (145, 115, 165), -1)
    cv2.rectangle(img, (60, 260), (660, 610), (40, 30, 50), 3)

    # Draw 4 vertical fingers + nail plates on the right side (at 5 px/mm)
    # Widths in px at 5 px/mm: 51 px (10.2 mm), 55 px (11.0 mm), 48 px (9.6 mm), 38 px (7.6 mm)
    orig_lms = np.zeros((21, 2), dtype=np.float32)
    finger_specs = [
        (8, 7, 760, 51),
        (12, 11, 880, 55),
        (16, 15, 1000, 48),
        (20, 19, 1110, 38),
    ]
    for tip_idx, dip_idx, cx, nail_w_px in finger_specs:
        cv2.rectangle(img, (cx - 38, 220), (cx + 38, 650), (140, 170, 210), -1)
        cv2.ellipse(img, (cx, 275), (nail_w_px // 2, 32), 0, 0, 360, (205, 210, 242), -1)
        orig_lms[tip_idx] = [float(cx), 220.0]
        orig_lms[dip_idx] = [float(cx), 375.0]
    orig_lms[4] = [700.0, 520.0]
    orig_lms[3] = [730.0, 600.0]

    return _encode_png(img), img, orig_lms


@pytest.fixture(autouse=True)
def _reset_limiter_and_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    limiter.reset()
    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("RATE_LIMIT", "30/minute")
    yield
    get_settings.cache_clear()


def test_measure_rejects_wrong_mime_type() -> None:
    client = TestClient(app)
    resp = client.post(
        "/api/v1/measure",
        files={"image": ("notes.txt", b"hello", "text/plain")},
        data={"hand": "left", "photo_type": "fingers"},
    )
    assert resp.status_code == 422


def test_measure_rejects_fake_image_bytes() -> None:
    client = TestClient(app)
    resp = client.post(
        "/api/v1/measure",
        files={"image": ("fake.jpg", b"not really a jpeg", "image/jpeg")},
        data={"hand": "left", "photo_type": "fingers"},
    )
    assert resp.status_code == 422


def test_measure_rejects_oversize_file() -> None:
    client = TestClient(app)
    oversize = b"\xff\xd8\xff" + (b"0" * (10 * 1024 * 1024 + 64))
    resp = client.post(
        "/api/v1/measure",
        files={"image": ("big.jpg", oversize, "image/jpeg")},
        data={"hand": "left", "photo_type": "fingers"},
    )
    assert resp.status_code == 413


def test_measure_returns_retake_for_blurry_and_missing_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "session_log_path", tmp_path / "session.jsonl")
    client = TestClient(app)

    # Blurry uniform grey image -> IMAGE_BLURRY
    blurry = np.full((480, 640, 3), 128, dtype=np.uint8)
    resp1 = client.post(
        "/api/v1/measure",
        files={"image": ("blur.png", _encode_png(blurry), "image/png")},
        data={"hand": "left", "photo_type": "fingers"},
    )
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "retake"
    assert resp1.json()["reason_code"] == "IMAGE_BLURRY"

    # Crisp textured image without note -> NOTE_NOT_FOUND
    rng = np.random.default_rng(9)
    no_note = np.clip(128 + rng.integers(-40, 41, size=(480, 640, 3)), 0, 255).astype(np.uint8)
    resp2 = client.post(
        "/api/v1/measure",
        files={"image": ("nonote.png", _encode_png(no_note), "image/png")},
        data={"hand": "right", "photo_type": "thumb"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "retake"
    assert resp2.json()["reason_code"] == "NOTE_NOT_FOUND"


def test_measure_success_and_feedback_logging_without_saving_images(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log_file = tmp_path / "session_log.jsonl"
    debug_dir = tmp_path / "debug"
    settings = get_settings()
    monkeypatch.setattr(settings, "session_log_path", log_file)
    monkeypatch.setattr(settings, "debug_output_dir", debug_dir)

    raw_png, orig_bgr, orig_lms = _make_synthetic_scene_with_note_and_nails()

    # Patch MediaPipe landmark inference for deterministic synthetic-hand testing
    def fake_hand_warp(bgr, homography, px_per_mm, selected_hand, photo_type, settings):
        warped_pts = cv2.perspectiveTransform(
            orig_lms.reshape(-1, 1, 2), homography
        ).reshape(-1, 2)
        margin_px = settings.hand_roi_margin_mm * px_per_mm
        min_x = float(np.min(warped_pts[:, 0]) - margin_px)
        max_x = float(np.max(warped_pts[:, 0]) + margin_px)
        min_y = float(np.min(warped_pts[:, 1]) - margin_px)
        max_y = float(np.max(warped_pts[:, 1]) + margin_px)
        t = np.array([[1.0, 0.0, -min_x], [0.0, 1.0, -min_y], [0.0, 0.0, 1.0]], dtype=np.float64)
        roi_bgr = cv2.warpPerspective(
            bgr,
            t @ homography,
            (int(round(max_x - min_x)), int(round(max_y - min_y))),
            borderMode=cv2.BORDER_REPLICATE,
        )
        return HandLandmarksResult(
            detected=True,
            roi_bgr=roi_bgr,
            roi_landmarks=warped_pts - np.array([min_x, min_y], dtype=np.float32),
            orig_landmarks=orig_lms,
            landmark_scores=np.full(21, 0.95, dtype=np.float32),
            roi_offset_xy=(min_x, min_y),
        )

    monkeypatch.setattr(
        "app.services.pipeline.detect_hand_and_warp_roi",
        fake_hand_warp,
    )

    client = TestClient(app)
    resp = client.post(
        "/api/v1/measure",
        files={"image": ("hand.png", raw_png, "image/png")},
        data={"hand": "left", "photo_type": "fingers", "debug": "true"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok", body
    assert [f["finger"] for f in body["fingers"]] == ["index", "middle", "ring", "little"]
    assert body["scale"]["px_per_mm"] == 10.0

    # Privacy check: debug=true must NOT write images when APP_ENV != dev
    assert not debug_dir.exists()

    # Feedback endpoint returns 204 and logs adjustments
    fb_resp = client.post(
        "/api/v1/feedback",
        json={
            "request_id": body["request_id"],
            "adjustments": [
                {"finger": "index", "hand": "left", "from": "4", "to": "5"}
            ],
        },
    )
    assert fb_resp.status_code == 204

    lines = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    allowed_keys = {
        "timestamp",
        "request_id",
        "hand",
        "photo_type",
        "status",
        "reason_code",
        "widths",
        "sizes",
        "adjustments",
    }
    for rec in lines:
        assert set(rec.keys()) == allowed_keys


def test_rate_limiting_returns_429(monkeypatch: pytest.MonkeyPatch) -> None:
    limiter.reset()
    monkeypatch.setenv("RATE_LIMIT", "2/minute")
    get_settings.cache_clear()

    client = TestClient(app)
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 200
    assert client.get("/api/v1/health").status_code == 429


@pytest.mark.skip(reason="Requires real hand + Nepali Rs 5 note photos in data/practice/.")
def test_real_practice_photos_pipeline() -> None:
    """Placeholder integration test for real user photos once supplied."""
    raise NotImplementedError


def test_four_photo_session_flow_and_manual_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify full 4-photo flow (left/right fingers+thumb) and optional manual fallback."""
    log_file = tmp_path / "session_e2e.jsonl"
    monkeypatch.setenv("ENABLE_MANUAL_FALLBACK", "true")
    get_settings.cache_clear()
    settings = get_settings()
    monkeypatch.setattr(settings, "session_log_path", log_file)

    raw_png, _, orig_lms = _make_synthetic_scene_with_note_and_nails()

    def fake_hand_warp(bgr, homography, px_per_mm, selected_hand, photo_type, settings):
        warped_pts = cv2.perspectiveTransform(
            orig_lms.reshape(-1, 1, 2), homography
        ).reshape(-1, 2)
        margin_px = settings.hand_roi_margin_mm * px_per_mm
        min_x = float(np.min(warped_pts[:, 0]) - margin_px)
        max_x = float(np.max(warped_pts[:, 0]) + margin_px)
        min_y = float(np.min(warped_pts[:, 1]) - margin_px)
        max_y = float(np.max(warped_pts[:, 1]) + margin_px)
        t = np.array([[1.0, 0.0, -min_x], [0.0, 1.0, -min_y], [0.0, 0.0, 1.0]], dtype=np.float64)
        roi_bgr = cv2.warpPerspective(
            bgr,
            t @ homography,
            (int(round(max_x - min_x)), int(round(max_y - min_y))),
            borderMode=cv2.BORDER_REPLICATE,
        )
        return HandLandmarksResult(
            detected=True,
            roi_bgr=roi_bgr,
            roi_landmarks=warped_pts - np.array([min_x, min_y], dtype=np.float32),
            orig_landmarks=orig_lms,
            landmark_scores=np.full(21, 0.95, dtype=np.float32),
            roi_offset_xy=(min_x, min_y),
        )

    monkeypatch.setattr("app.services.pipeline.detect_hand_and_warp_roi", fake_hand_warp)
    client = TestClient(app)

    for hand in ("left", "right"):
        for photo_type in ("fingers", "thumb"):
            resp = client.post(
                "/api/v1/measure",
                files={"image": (f"{hand}_{photo_type}.png", raw_png, "image/png")},
                data={"hand": hand, "photo_type": photo_type},
            )
            assert resp.status_code == 200
            payload = resp.json()
            assert payload["status"] == "ok"
            expected = ["thumb"] if photo_type == "thumb" else ["index", "middle", "ring", "little"]
            assert [f["finger"] for f in payload["fingers"]] == expected

    # Manual tap-to-mark fallback: 51 px apart at 5 px/mm -> 10.2 mm -> size "4"
    manual_resp = client.post(
        "/api/v1/measure-manual",
        files={"image": ("manual.png", raw_png, "image/png")},
        data={
            "hand": "left",
            "photo_type": "thumb",
            "points_json": json.dumps(
                [{"finger": "thumb", "p1": [700.0, 400.0], "p2": [751.0, 400.0]}]
            ),
        },
    )
    assert manual_resp.status_code == 200
    manual_data = manual_resp.json()
    assert manual_data["fingers"][0]["width_mm"] == pytest.approx(10.2, abs=0.1)
    assert manual_data["fingers"][0]["size"] == "4"
