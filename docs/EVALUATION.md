# Evaluation & Calibration Protocol

This document explains how to run the 10-participant accuracy study, inspect segmentation overlays, and fit linear calibration parameters.

---

## 1. Preparing Evaluation Data

Place evaluation photos and `ground_truth.csv` inside the gitignored `data/evaluation/` directory:

```text
data/evaluation/
├── ground_truth.csv
├── p01_left_fingers.jpg
├── p01_left_thumb.jpg
├── p01_right_fingers.jpg
├── p01_right_thumb.jpg
└── ...
```

**`ground_truth.csv` schema:**
```csv
participant_id,hand,finger,caliper_mm,photo_file
p01,left,thumb,12.1,p01_left_thumb.jpg
p01,left,index,10.2,p01_left_fingers.jpg
p01,left,middle,11.0,p01_left_fingers.jpg
p01,left,ring,9.5,p01_left_fingers.jpg
p01,left,little,7.6,p01_left_fingers.jpg
```

---

## 2. Inspecting Debug Overlays (`draw_debug.py`)

To verify note detection, MediaPipe fingertip placement, crop windows, and GrabCut/k-means nail masks on any single photo:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python scripts\draw_debug.py --image ..\data\practice\sample.jpg --hand left --photo-type fingers
```

The overlay image is written to `data/debug/<stem>_debug.png` (gitignored).

---

## 3. Running Accuracy Evaluation (`evaluate.py`)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python scripts\evaluate.py
```

Optional flags: `--csv`, `--photos-dir`, `--out-dir`.

**Reported Metrics (overall and per finger):**
1. **Mean Absolute Error (MAE) in mm** (primary metric, reported first)
2. **Percent exact size** (`predicted_size == ground_truth_size`)
3. **Percent within one size** (`|pred - gt| <= 1`)

Outputs saved to `data/evaluation/results/`:
- `evaluation_results.csv` (per-nail predictions and errors)
- `evaluation_summary.csv` (overall and per-finger summary)
- `evaluation_error_chart.png` (MAE bar chart)

---

## 4. Fitting Calibration (`fit_calibration.py`)

To correct systematic bias caused by nail curvature and the nail sitting slightly above the table plane:

```powershell
# Dry run (prints train/test split and held-out MAE without modifying calibration.json)
python scripts\fit_calibration.py

# Write fitted slope and intercept to backend/app/data/calibration.json
python scripts\fit_calibration.py --write
```

- The script splits **by `participant_id`** (50% train, 50% held-out test) — never by individual nail — to prevent data leakage across fingers of the same person.
- Re-run `python scripts\evaluate.py` after writing `calibration.json` to confirm held-out MAE and size accuracy improve.
