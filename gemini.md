## 1. Goal and context
Build a working prototype for Press on Nang, a small press-on nail business in Kathmandu, Nepal. Customers cannot try press-ons before buying, so wrong sizes cause returns and long chat threads. The app lets a customer photograph each hand beside a Nepali Rs 5 banknote (the reference note) and returns a recommended press-on size for every finger of both hands.

Pipeline: photo -> quality checks -> find the note and compute scale (mm per pixel) -> find hand and fingertips -> isolate each nail -> measure width in mm -> apply calibration correction -> match to the size chart -> return sizes.

Architecture:
- Mobile app: Expo (React Native, TypeScript), run on a Samsung Galaxy M32 (Android) through Expo Go.
- Backend: Python (64-bit; detect the installed version with `python --version` and adapt, recommending Python 3.11 if none is installed) with FastAPI, OpenCV, NumPy, and MediaPipe Hand Landmarker.
- Development machine: Windows laptop (PowerShell). Run locally only. No cloud deployment in this run.
- No database, no user accounts, no payments or checkout. English only.

## 2. Repository layout (monorepo)
  README.md, gemini.md (short project identity), .gitignore
  backend/
    app/main.py, config.py, schemas.py
    app/api/routes.py
    app/services/image_io.py, quality.py, note_detector.py, hand_landmarks.py,
                  nail_segmenter.py, measure.py, size_matcher.py, session_log.py
    app/data/size_chart.json, note_spec.json, calibration.json
    app/models/            (hand_landmarker.task, downloaded by script, gitignored)
    scripts/download_model.py, draw_debug.py, evaluate.py, fit_calibration.py
    tests/
    requirements.txt, .env.example
  mobile/                  (Expo project, TypeScript, expo-router)
    app/                   (screens)
    src/components, src/theme, src/api, src/store, src/utils
  data/                    (gitignored) practice/, evaluation/
  docs/                    ARCHITECTURE.md, API.md, ASSUMPTIONS.md, EVALUATION.md, RUN_ON_WINDOWS.md
## 9. Privacy and security (non-negotiable)
- Process images in memory only. Never save images, log image bytes, or return the uploaded image. Debug overlays only when APP_ENV=dev, written to a gitignored folder.
- The session log (JSON lines) stores only: timestamp, request_id, hand, photo_type, status, reason_code, widths, sizes, and adjustments. No photos, names, IP addresses, or device identifiers.
- Validate all inputs, set size and time limits, return generic error messages, and keep secrets in .env (provide .env.example). Note in the docs that production use needs HTTPS.
- The app must obtain consent before opening the camera and show the privacy notice.
- Respect dependency licenses and list them in docs/ARCHITECTURE.md.