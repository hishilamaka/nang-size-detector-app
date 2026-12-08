# Assumptions & Design Defaults

All ambiguous specifications or prototype defaults chosen during implementation are recorded below so they can be verified or tuned with real participant data.

1. **Python & MediaPipe Version on Windows:**
   - The development laptop runs 64-bit **Python 3.13.5**. `mediapipe==0.10.35` provides official Windows `win_amd64` wheels compatible with Python 3.13 and includes the MediaPipe Tasks `HandLandmarker` API (`hand_landmarker.task`).

2. **UI Error & Error-Container Color Tokens (`mobile/src/theme/tokens.ts`):**
   - The design system specifies exact Porcelain/Slate/Dusty/Mist/Soft-Sage tokens and leaves error colors to be approximated harmoniously.
   - Chosen tokens (all WCAG AA compliant):
     - `error`: `#B33A3A`
     - `errorContainer`: `#FDECEC`
     - `onErrorContainer`: `#7F1D1D`
   - Supporting surface tokens:
     - `border`: `#DCE3EE`
     - `disabledBg`: `#E3E8F0`
     - `disabledText`: `#42474E`
     - `onSoftSage`: `#244A2C`

3. **Reference Banknote Dimensions (`backend/app/data/note_spec.json`):**
   - Defaults to `long_side_mm = 120.0`, `short_side_mm = 70.0`, `tolerance_pct = 5.0`, and `verified_with_caliper = false`.
   - Must be verified with a physical caliper measurement of the actual Nepali Rs 5 note used in testing before relying on measurements for orders.

4. **Between-Size Boundary Formula (`backend/app/services/size_matcher.py`):**
   - At the boundary midpoint between adjacent sizes `(wider, narrower)` separated by `step = wider.width_mm - narrower.width_mm`:
     `margin = min(0.3 mm, 0.25 * step)`
   - This produces `0.125 mm` on `0.5 mm` steps and `0.25 mm` on `1.0 mm` steps, matching the examples in `docs/PROJECT_BRIEF.md` Section 7.
   - Exact ties and `between_sizes` cases always recommend the wider size first (lower label number), with the narrower size returned as `alt_size`.

5. **Out-of-Range & End-Margin Behavior:**
   - Widths within `0.5 mm` beyond size `"0"` (`13.0–13.5 mm`) or `"11"` (`5.5–6.0 mm`) return the end size with `needs_review = true`.
   - Widths beyond `0.5 mm` (`> 13.5 mm` or `< 5.5 mm`) return `size = null`, `out_of_range = "above_largest" | "below_smallest"`, `alt_size = "0" | "11"`, and a custom-fit message.

6. **Handedness Handling (`backend/app/services/hand_landmarks.py`):**
   - MediaPipe's handedness classifier can invert left/right labels on non-mirrored rear-camera photos. The hand selected by the customer in the app is treated as ground truth, and a mismatch produces a non-blocking warning only.

7. **Calibration Defaults (`backend/app/data/calibration.json`):**
   - Initialized to `slope = 1.0`, `intercept = 0.0`, `per_finger_overrides = {}`, `fitted_on = null`.
   - Until fitted with `scripts/fit_calibration.py --write` on the 10-participant evaluation dataset, `width_mm` equals `raw_width_mm`.

8. **Nail Segmentation & Width Thresholds (`backend/app/config.py`):**
   - Nail center estimated at `T - 0.35 * (T - D)` in the `10 px/mm` top-down ROI plane, cropped to `±20 mm`, rotated upright, segmented via `cv2.grabCut` (5 iterations) with LAB `k`-means (`k=3`) fallback, and measured at the `95th` percentile of mask row widths.
   - Plausible nail area bounds default to `15.0–450.0 mm²`, plausible width bounds to `4.0–25.0 mm`, minimum solidity `0.85`, and minimum confidence `0.55`. All thresholds are exposed via `.env` / `config.py` for tuning on `data/practice/`.
