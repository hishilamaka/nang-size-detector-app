# PROJECT BRIEF: "Nang Size Detector" - custom-fit press-on nail sizing app

## 0. How to work
- Before writing code, produce an implementation plan and task list, then pause for my approval.
- After approval, work through the phases in section 12 without stopping, running tests at the end of each phase.
- Never invent real-world data (photos, caliper values). The size chart and note size in section 7 are real values supplied by me; everything else that is missing must be a clearly marked placeholder listed in the README under "Values I must supply".
- If something is ambiguous, choose the simplest reasonable default, record it in docs/ASSUMPTIONS.md, and continue.
- Write readable code with type hints, docstrings, and short comments. I am a data science student and must be able to explain every module.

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

## 3. Design system (attached images + these exact tokens)
Follow the attached "Atelier Fit" design images for layout, spacing, and components, but use the app name "Nang Size Detector" everywhere. Colors (put all in mobile/src/theme/tokens.ts; no hardcoded colors in components):
- canvas / background: Porcelain Blue #F6F8FC
- elevated cards (instructions, results): Pure White #FFFFFF
- primary actions, step indicators, measurement highlights: Slate Blue #3C6186 and Dusty Blue #7094BC
- privacy notices and calibration-success states: Mist Blue #E9F1FF and Soft Sage #DCE8DC
- text: Deep Ink #171C22 (primary) and Cool Slate #42474E (secondary)
- error and error-container colors: approximate from the attached image and note it in ASSUMPTIONS.md.
Contrast rule: white text only on Slate Blue (Dusty Blue is too light for white text); use Dusty Blue for fills, bars, and icons only. All body text must meet WCAG AA contrast.
Fonts: Playfair Display (headings), Poppins (body), Source Code Pro (numbers such as widths in mm), loaded with @expo-google-fonts.
Components: filled and outlined buttons, cards, checkbox, segmented toggles, status chips, a 3-step progress bar, and a bottom sheet.
Copy changes: wherever the design says "reference card," write "reference note (Nepali Rs 5 note)". Do not show any accuracy claim such as "0.1 mm precision"; show widths to one decimal ("10.2 mm") and never claim accuracy that has not been validated.

## 4. Mobile app: screens and behavior
Both hands are measured. For each hand there are two photos: first the four fingers (index to little finger) together, then the thumb separately.

Step 1 of 3, "Let's find your perfect fit":
- Illustration, the line "2 photos per hand: 4 fingers, then thumb", a "Before you begin" checklist (hand flat on a plain surface, fingers then thumb photographed separately, reference note beside the hand), and the privacy card ("Your photo is used only to measure your nails and is deleted after the measurement process").
- A required consent checkbox gates the Continue button. Store the consent timestamp and consent text version in AsyncStorage. Show "Takes less than a minute."

Step 2 of 3, "Position your hand":
- Toggles for Left Hand / Right Hand and Your Fingers / Thumb Only. A small progress indicator shows which of the four photos (left fingers, left thumb, right fingers, right thumb) the customer is on and which are done.
- Camera preview with expo-camera (CameraView), back camera, flash off by default (glare risk), and an SVG overlay (react-native-svg) with a hand outline (or a thumb outline in Thumb Only mode) and a note-shaped rectangle. The overlay is a guide only and does no detection. Show a tip to hold the phone about 25 to 30 cm directly above the table, so the hand and note fill the frame.
- Chips: "Ready" when the camera is ready. Checklist: fingers separated, keep palm flat, note fully visible, avoid shadows and glare.
- Controls: shutter, gallery picker (expo-image-picker), flash toggle.
- After capture, show the photo with Use photo / Retake. Before upload, resize with expo-image-manipulator so the long side is at most 3000 px (JPEG quality 0.9). Keep high resolution: at 0.5 mm size steps, a small downscale would cost accuracy. Upload as multipart/form-data and show "Measuring your nails...".
- If the backend returns status "retake," show its message in a modal with a Retake button.
- The customer may do the hands in either order, and after one hand finishes, offer "Measure the other hand".

Step 3 of 3, "Your nail sizes":
- Header with the hand name and "Calibrated to reference note", and a Switch Hand button that keeps both hands' results in state.
- Table: Finger | Width (mono font, mm) | Nail Size. For between-size cases show both labels (for example "8/9") in a highlighted row, with a short line explaining that the wider size is recommended. For out-of-range widths show "Contact us" with the message from the API.
- "Relative Nail Widths" horizontal bars with mm labels.
- Buttons: Adjust My Sizes (bottom sheet with a stepper per finger; adjusted rows are marked), Share With My Order (builds a text summary, opens the native share sheet, and offers copy via expo-clipboard), Measure Again (resets the current hand).
- Summary format: "Left hand: thumb 1, index 4, middle 3, ring 5, little 8/9. Right hand: ... Measured with Nang Size Detector."
- After an adjustment, send POST /api/v1/feedback (request_id and size changes only, no photos).
- Any example values shown in mock screens or tests must be consistent with the real size chart in section 7 (for example thumb 12.1 mm -> size 1, index 10.2 mm -> size 4, little 7.5 mm -> 8/9).

Technical requirements:
- Expo SDK current stable, TypeScript strict mode, expo-router, state in Zustand (consent, selected hand, photo type, results per hand and per photo, adjustments).
- API base URL from EXPO_PUBLIC_API_URL (the laptop's LAN IP, e.g. http://192.168.x.x:8000); typed API client with a 30 s timeout and friendly errors for no network, timeout, and server error.
- Handle camera permission denied with a clear screen and a settings link.
- Accessibility: labels on all controls, 44 px minimum touch targets.
- Must run in Expo Go on Android with no custom native modules.

## 5. Backend API
Base path /api/v1. CORS: allow only origins from an environment variable. Limit uploads to 10 MB, accept only image/jpeg and image/png, verify content by decoding, and never trust file extensions. Rate limit with slowapi (default 30 requests per minute per IP, configurable).

GET /health -> {"status": "ok", "version": "..."}
GET /size-chart -> the loaded size chart and in-between rule.

POST /measure (multipart/form-data)
  fields: image (file), hand ("left"|"right"), photo_type ("fingers"|"thumb"), debug (bool, honored only when APP_ENV=dev)
  200 OK, success:
    {
      "status": "ok", "request_id": "uuid", "hand": "left", "photo_type": "fingers",
      "scale": {"px_per_mm": 10.0, "note_aspect_error_pct": 1.2},
      "fingers": [
        {"finger": "index", "raw_width_mm": 10.0, "width_mm": 10.2,
         "size": "4", "alt_size": null, "between_sizes": false,
         "out_of_range": null, "confidence": 0.86, "needs_review": false}
      ],
      "quality": {"blur_score": 140.2, "brightness": 128, "glare_pct": 0.4,
                  "note_visible": true, "hand_detected": true},
      "warnings": [], "message": ""
    }
  200 OK, photo not usable:
    {"status": "retake", "request_id": "...", "reason_code": "NOTE_PARTIAL",
     "message": "The note is cut off. Move it fully into the frame and retake."}
    Reason codes: NOTE_NOT_FOUND, NOTE_PARTIAL, NOTE_DISTORTED, HAND_NOT_FOUND, FINGERS_MISSING, IMAGE_BLURRY, TOO_DARK, TOO_BRIGHT, GLARE. Each has a plain-language message.
  422 invalid input, 413 file too large, 429 rate limited, 500 generic message with server-side logging only.
  For photo_type "thumb", return only the thumb. For "fingers", return index, middle, ring, and little.

POST /feedback  {"request_id": "...", "adjustments": [{"finger": "index", "hand": "left", "from": "4", "to": "5"}]} -> 204. Append to the session log.

Validate all bodies with Pydantic models in schemas.py. Describe the API in docs/API.md.

## 6. Image-processing pipeline (each step is its own tested function)
Use OpenCV, NumPy, and MediaPipe Tasks HandLandmarker. Do not use the deprecated mp.solutions.hands interface. scripts/download_model.py downloads hand_landmarker.task (verify the official URL in Google's MediaPipe Hand Landmarker guide) into app/models/.

1. Decode and normalize (image_io.py): decode bytes, apply EXIF orientation, convert to BGR, cap the long side at 3000 px, and keep the scale factor. Never write the image to disk.

2. Quality checks (quality.py), thresholds configurable in config.py:
   - Blur: variance of the Laplacian on grayscale (default minimum 80, to tune on practice photos).
   - Brightness: mean gray between 60 and 200.
   - Glare: fraction of near-saturated pixels (>250) above 2% -> GLARE.

3. Note detection and scale (note_detector.py):
   - Grayscale, Gaussian blur, Canny edges, dilate, find contours.
   - Candidates must approximate (cv2.approxPolyDP) to 4 convex corners with area between 3% and 40% of the image.
   - Order the corners and compare the long and short side lengths with note_spec.json (long 120 mm, short 70 mm, tolerance 5%), independent of orientation. Reject if the contour touches the image border (NOTE_PARTIAL) or the ratio is off (NOTE_DISTORTED).
   - Fallback if edges fail on a low-contrast note: HSV color segmentation or adaptive thresholding.
   - Compute a homography H from the image to a top-down plane at 10 px/mm in which the note is an exact rectangle. Return H, px_per_mm, and the aspect error.

4. Hand and fingertip detection (hand_landmarks.py):
   - Run HandLandmarker on the original image (not warped), num_hands=1, with configurable confidence thresholds.
   - 21 landmarks per hand: fingertips are indices 4, 8, 12, 16, 20; the joint behind each tip (DIP, or IP for the thumb) is 3, 7, 11, 15, 19.
   - MediaPipe's handedness label can be inverted for non-mirrored photos, so treat the hand selected in the app as the truth and use the detected label only for a soft warning.
   - Map landmarks through H into the top-down plane. Warp only a region of interest around the hand (landmark bounding box plus a margin, limited to 400 x 300 mm) to create the measurement image, so distances are in one uniform scale and processing stays fast.

5. Nail region and segmentation (nail_segmenter.py):
   - For each finger, take tip T and joint D in the top-down plane. The finger axis is T - D. The nail center is about T - 0.35 * (T - D) (configurable). Crop a square window of about 20 mm half-width around it, and rotate it so the finger points up.
   - Segment with cv2.grabCut (5 iterations) initialized from a mask: a small inner ellipse = definite foreground, outside a larger ellipse = definite background, the rest probable.
   - Fallback: k-means (k=3) in LAB color on the crop; choose the cluster nearest the ellipse center.
   - Clean with morphological opening, keep the largest connected component, and compute solidity and area. If solidity < 0.85 or the area is implausible, set needs_review and lower confidence.

6. Width measurement (measure.py):
   - Count mask pixels per row across the nail's rows and take the 95th percentile of the row widths, then divide by px_per_mm.
   - Reject implausible values (below 4 mm or above 25 mm, configurable) as needs_review.
   - Apply the calibration correction from calibration.json: corrected = slope * raw + intercept (defaults 1.0 and 0.0), with optional per-finger overrides. This corrects for nail curvature and for the nail sitting slightly above the table plane.

7. Size matching (size_matcher.py): see section 7.

8. Confidence: combine mask solidity, area plausibility, landmark visibility, and the note aspect error into a 0-1 score. Set needs_review below a configurable threshold.

9. Optional tap-to-mark fallback: POST /measure-manual with the image and two tapped edge points per nail. It computes the width from the points using the same scale. Implement after the main flow works, behind a feature flag.

## 7. Real data files (use exactly these values)
size_chart.json (labels are STRINGS; size "0" is valid, so never rely on truthiness; widths in mm). Sizes are not evenly spaced, and a lower label means a wider nail:
  [{"label":"0","width_mm":13.0},{"label":"1","width_mm":12.0},{"label":"2","width_mm":11.5},
   {"label":"3","width_mm":11.0},{"label":"4","width_mm":10.0},{"label":"5","width_mm":9.5},
   {"label":"6","width_mm":9.0},{"label":"7","width_mm":8.5},{"label":"8","width_mm":8.0},
   {"label":"9","width_mm":7.0},{"label":"10","width_mm":6.5},{"label":"11","width_mm":6.0}]
note_spec.json: {"name": "Nepal Rs 5 note", "long_side_mm": 120.0, "short_side_mm": 70.0, "tolerance_pct": 5.0, "verified_with_caliper": false}. Warn in the README that I must measure my actual note and update these values.
calibration.json: slope 1.0, intercept 0.0, per-finger overrides empty, fitted_on null.
config.py with pydantic-settings reading .env: APP_ENV, ALLOWED_ORIGINS, MAX_UPLOAD_MB, RATE_LIMIT, and every threshold above. Never hardcode these values in code.

Matching rules:
- Choose the size whose width is nearest to the corrected width. A tie goes to the wider size.
- The boundary between two neighbors is their midpoint. If the width is within margin of a boundary, set between_sizes true, recommend the WIDER size (a slightly wide nail can be filed to fit, but a narrow one cannot be enlarged), and return the narrower as alt_size.
- margin = min(0.3 mm, 0.25 x the smaller of the two adjacent steps). With 0.5 mm steps this gives 0.125 mm, and with 1 mm steps 0.25 mm. Put the formula in config and document it.
- Out of range: if the width is more than 0.5 mm wider than size 0 (13.0 mm) or more than 0.5 mm narrower than size 11 (6.0 mm), return size null, out_of_range "above_largest" or "below_smallest", the nearest size as alt_size, and a message ("Wider than our largest size (13 mm). Please contact us for a custom fit."). Within 0.5 mm beyond the ends, return the end size and flag needs_review.

## 8. Windows setup and local run (write docs/RUN_ON_WINDOWS.md)
- PowerShell commands: create and activate a virtual environment (`python -m venv .venv`, `.venv\Scripts\Activate.ps1`; mention the execution-policy fix), `pip install -r requirements.txt` with pinned versions that work with MediaPipe on Windows, `python scripts/download_model.py`, and `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- How to find the laptop's IPv4 address (`ipconfig`) and put it in EXPO_PUBLIC_API_URL.
- Allow Python and Node through Windows Firewall on private networks, and test from the phone's browser at http://LAPTOP_IP:8000/health before opening the app.
- Phone and laptop must be on the same Wi-Fi. If the network isolates devices, explain `npx expo start --tunnel` for the app and a free tunnel for the backend.
- Expo: `npm install`, `npx expo start`, scan the QR code with Expo Go on the Samsung M32.

## 9. Privacy and security (non-negotiable)
- Process images in memory only. Never save images, log image bytes, or return the uploaded image. Debug overlays only when APP_ENV=dev, written to a gitignored folder.
- The session log (JSON lines) stores only: timestamp, request_id, hand, photo_type, status, reason_code, widths, sizes, and adjustments. No photos, names, IP addresses, or device identifiers.
- Validate all inputs, set size and time limits, return generic error messages, and keep secrets in .env (provide .env.example). Note in the docs that production use needs HTTPS.
- The app must obtain consent before opening the camera and show the privacy notice.
- Respect dependency licenses and list them in docs/ARCHITECTURE.md.

## 10. Testing
- pytest with synthetic images: draw a rectangle of known size, apply a perspective warp, and check px_per_mm is within 1% of the truth; check that partial and distorted notes are rejected.
- size_matcher tests: exact matches for all 12 sizes, label "0", the boundaries between every neighboring pair (0.5 mm and 1 mm steps), ties, values just inside and outside the 0.5 mm end margins, and out-of-range responses.
- Quality-check tests (blurred, dark, glare images) and API tests with FastAPI TestClient (valid request, wrong file type, oversize file, rate limit, retake responses).
- Tests must not need real photos. Mark any test that needs my real photos as skipped with a clear reason.

## 11. Evaluation tools (for my 10-participant study)
- scripts/draw_debug.py: save an overlay with the note outline, fingertip points, crop windows, and nail masks for a photo.
- scripts/evaluate.py: reads data/evaluation/ground_truth.csv (participant_id, hand, finger, caliper_mm, photo_file), runs the pipeline, and reports mean absolute error in mm (first), percent exact size, and percent within one size, overall and per finger, saved as CSV and a chart.
- scripts/fit_calibration.py: fits slope and intercept by linear regression on half of the participants (split by participant, not by nail) and reports the error on the other half. It writes calibration.json only when I pass --write.

## 12. Phases and acceptance criteria
Phase A: scaffold both projects, config, schemas, size chart, /health, requirements, README skeleton, and a mobile app that calls /health and shows the result.
Phase B: backend services with unit tests (sections 6, 7, and 10) on synthetic data.
Phase C: debug and evaluation scripts (section 11).
Phase D: mobile screens per sections 3 and 4 with the design tokens.
Phase E: integrate end to end (four photos -> sizes for both hands -> share summary), including retake handling and adjustments.
Phase F: docs and a walkthrough with screenshots of each screen.

Done means:
1. The backend runs with uvicorn on 0.0.0.0:8000 and /docs shows the API.
2. `npx expo start` opens the app in Expo Go on my Samsung M32 over the same Wi-Fi, and the full flow works against my laptop's IP.
3. All pytest tests pass.
4. RUN_ON_WINDOWS.md and README let me set everything up from scratch, supply real values, and run the evaluation.
5. No photo is ever written to disk in normal operation.