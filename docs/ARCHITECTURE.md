# Architecture — Nang Size Detector

Nang Size Detector is a monorepo consisting of a **FastAPI + OpenCV + MediaPipe** backend (`backend/`) and an **Expo React Native (TypeScript)** mobile client (`mobile/`) designed to run locally on a Windows laptop and an Android phone (Samsung Galaxy M32) via Expo Go.

---

## 1. End-to-End Measurement Pipeline

```text
Mobile Photo (<= 3000 px JPEG)
  │  POST /api/v1/measure (multipart/form-data)
  ▼
1. image_io.py       Decode JPEG/PNG bytes in memory, apply EXIF orientation,
                     convert to BGR, cap long side at 3000 px
  ▼
2. quality.py        Check blur (Laplacian var >= 80), brightness (60-200),
                     glare (>250 <= 2%) -> else return status="retake"
  ▼
3. note_detector.py  Find Nepali Rs 5 note (Canny+close 4-corner quad, 3%-40% area,
                     HSV/adaptive fallback), reject border-touch (NOTE_PARTIAL)
                     or bad aspect ratio (NOTE_DISTORTED), fit homography H @ 10 px/mm
  ▼
4. hand_landmarks.py Run MediaPipe HandLandmarker on original BGR image (num_hands=1),
                     verify required fingertips/joints, project landmarks via H,
                     warp hand ROI (<= 400 x 300 mm)
  ▼
5. nail_segmenter.py Extract 20 mm half-width upright crop at T - 0.35*(T - D),
                     segment with GrabCut (5 iters) + LAB k-means (k=3) fallback,
                     morphological open + largest CC -> solidity & area
  ▼
6. measure.py        95th percentile row width / px_per_mm -> raw_width_mm,
                     apply calibration.json (slope * raw + intercept),
                     combine solidity, area, width, landmark & note into confidence
  ▼
7. size_matcher.py   Match calibrated width to size_chart.json ("0"-"11"),
                     apply between-size wider recommendation & out-of-range rules
  ▼
8. session_log.py    Append metadata-only JSON line (no image bytes, IPs, or names)
```

---

## 2. Module Guide

### Backend (`backend/app/`)
- **`main.py`**: Initializes FastAPI, configures CORS from `ALLOWED_ORIGINS`, attaches the `slowapi` rate limiter, and registers a generic `500` exception handler so stack traces are logged server-side only.
- **`config.py`**: `pydantic-settings` configuration reading `.env` for all limits, file paths, and CV thresholds.
- **`schemas.py`**: Strict Pydantic v2 contracts for `/health`, `/size-chart`, `/measure`, `/feedback`, and `/measure-manual`.
- **`api/routes.py`**: Request validation (10 MB upload cap -> `413`, MIME + content checks -> `422`), rate limiting (`429`), and response orchestration.
- **`services/pipeline.py`**: Shared orchestrator called by both API routes and offline scripts (`draw_debug.py`, `evaluate.py`, `fit_calibration.py`).

### Mobile (`mobile/`)
- **`app/index.tsx` (Step 1)**: Onboarding checklist, privacy card, and required consent checkbox persisted with timestamp + text version in `AsyncStorage`.
- **`app/capture.tsx` (Step 2)**: Left/Right and Four Fingers/Thumb toggles, 4-photo progress tracker, `CameraView` with `react-native-svg` guide overlay, flash off by default, gallery picker, high-res resize (`<= 3000 px`, JPEG `0.9`), and `RetakeModal`.
- **`app/results.tsx` (Step 3)**: Hand measurement summary, `Finger | Width | Nail Size` table with highlighted between-size rows, `Relative Nail Widths` bars, `Adjust My Sizes` bottom sheet (`POST /api/v1/feedback`), and `Share With My Order` (native share + clipboard).
- **`src/theme/tokens.ts`**: Centralized Porcelain Blue / Slate Blue / Dusty Blue / Mist Blue / Soft Sage tokens and fonts (`Playfair Display`, `Poppins`, `Source Code Pro`).
- **`src/store/useSizingStore.ts`**: Zustand store holding consent state, active hand/photo selection, both hands' measurement responses, and user adjustments.

---

## 3. Privacy & Security Design

1. **In-Memory Image Processing**: Uploaded photos are decoded directly from `UploadFile` bytes into NumPy arrays and discarded when the request completes. No photos are saved to disk or logged. Dev debug overlays are only written to gitignored `data/debug/` when `APP_ENV=dev` and `debug=true`.
2. **Minimal Session Log (`data/session_log.jsonl`)**: Records only `timestamp`, `request_id`, `hand`, `photo_type`, `status`, `reason_code`, `widths`, `sizes`, and `adjustments`. Never stores images, names, IP addresses, or device IDs.
3. **Consent Before Camera**: Step 1 gates navigation to the camera behind an explicit privacy notice and consent checkbox.
4. **Transport Security Note**: Local prototyping runs over HTTP on a private LAN. **Any production or public deployment MUST terminate TLS (HTTPS)** to protect hand photos and measurements in transit.

---

## 4. Dependency Licenses

### Backend (Python)
| Package | License | Purpose |
|---|---|---|
| FastAPI | MIT | Web API framework |
| Uvicorn | BSD-3-Clause | ASGI server |
| Pydantic / pydantic-settings | MIT | Schema & env validation |
| python-multipart | Apache-2.0 | Multipart file uploads |
| slowapi | MIT | IP rate limiting |
| OpenCV (`opencv-python`) | Apache-2.0 | Image processing & homography |
| NumPy | BSD-3-Clause | Array math & percentiles |
| MediaPipe | Apache-2.0 | `HandLandmarker` task inference |
| Pillow | MIT-CMU | Image format verification & EXIF transpose |
| Matplotlib | PSF / Matplotlib | Evaluation error charts |
| pytest / httpx | MIT / BSD-3-Clause | Automated test suite |

### Mobile (Expo / JavaScript)
| Package | License | Purpose |
|---|---|---|
| Expo & `expo-*` modules (`expo-router`, `expo-camera`, `expo-image-picker`, `expo-image-manipulator`, `expo-clipboard`, `expo-font`, `expo-linking`, `expo-constants`, `expo-status-bar`) | MIT | App runtime, navigation, camera, image resize |
| React / React Native | MIT | UI rendering |
| `react-native-svg` | MIT | Guide overlays & Step 1 illustration |
| `react-native-safe-area-context` / `react-native-screens` | MIT | Safe area & native navigation primitives |
| `@react-native-async-storage/async-storage` | MIT | Consent persistence |
| `zustand` | MIT | Client state management |
| `@expo-google-fonts/*` | SIL OFL 1.1 / MIT | `Playfair Display`, `Poppins`, `Source Code Pro` |
| `@expo/vector-icons` | MIT | Ionicons UI iconography |
