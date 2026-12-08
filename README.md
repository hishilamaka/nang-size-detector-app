# Nang Size Detector

A prototype press-on nail sizing app for **Press on Nang** (Kathmandu, Nepal). Customers photograph each hand beside a **Nepali Rs 5 banknote** (the reference note) and receive recommended press-on nail sizes (`"0"`–`"11"`) for all 10 fingers.

## Repository Structure

- `backend/` — FastAPI + OpenCV + NumPy + MediaPipe Hand Landmarker API
- `mobile/` — Expo (React Native, TypeScript, `expo-router`) app for Android (Expo Go)
- `data/` — Gitignored folder for practice/evaluation photos and dev debug overlays
- `docs/` — Architecture, API, assumptions, evaluation protocol, and Windows setup guide

## Values I Must Supply

Before trusting measurements for customer orders, you must supply and verify these real-world values:

1. **Rs 5 note caliper dimensions (`backend/app/data/note_spec.json`):**
   - Currently `long_side_mm: 120.0`, `short_side_mm: 70.0`, `verified_with_caliper: false`.
   - Measure your actual Nepali Rs 5 note with a digital caliper and update `long_side_mm`, `short_side_mm`, and set `"verified_with_caliper": true`.
2. **Practice & evaluation photos (`data/practice/`, `data/evaluation/`):**
   - Place real hand + Rs 5 note photos in `data/practice/` (for tuning quality/segmentation thresholds) and `data/evaluation/` (for the 10-participant study).
3. **Ground-truth caliper measurements (`data/evaluation/ground_truth.csv`):**
   - Columns: `participant_id,hand,finger,caliper_mm,photo_file`.
4. **Fitted calibration parameters (`backend/app/data/calibration.json`):**
   - Defaults are `slope: 1.0`, `intercept: 0.0`, `fitted_on: null`.
   - After collecting evaluation data, run `python scripts/fit_calibration.py --write` to fit and save `calibration.json`.
5. **Laptop LAN IP (`mobile/.env`):**
   - Copy `mobile/.env.example` to `mobile/.env` and set `EXPO_PUBLIC_API_URL=http://<YOUR_LAPTOP_IPV4>:8000`.
6. **Backend CORS & Secrets (`backend/.env`):**
   - Copy `backend/.env.example` to `backend/.env` and update `ALLOWED_ORIGINS` if needed.

## Quick Start (Windows PowerShell)

See [docs/RUN_ON_WINDOWS.md](docs/RUN_ON_WINDOWS.md) for full step-by-step instructions.

```powershell
# Backend
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/download_model.py
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

```powershell
# Mobile (new PowerShell window)
cd mobile
npm install
npx expo start
```
