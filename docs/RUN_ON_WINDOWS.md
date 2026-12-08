# Running on Windows (PowerShell) & Samsung Galaxy M32

Follow these steps from scratch to run both the FastAPI backend and the Expo Go mobile app locally on Windows.

---

## 1. Prerequisites

- **Python 3.11–3.13 (64-bit)** (verified with Python 3.13.5 on this machine).
- **Node.js LTS** (with `npm`).
- **Expo Go** installed on your **Samsung Galaxy M32** (Android), connected to the **same Wi-Fi network** as your Windows laptop.

---

## 2. Backend Setup (PowerShell)

1. Open PowerShell in the project root and enter `backend`:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   > **If PowerShell blocks `Activate.ps1`** with an execution policy error, run once:
   > ```powershell
   > Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
   > ```

2. Install pinned Python dependencies and download the MediaPipe `HandLandmarker` model:
   ```powershell
   pip install -r requirements.txt
   python scripts\download_model.py
   ```

3. Configure environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Keep `APP_ENV=dev` during local testing (or set `APP_ENV=prod` to disable debug overlay writes entirely).

4. Start the backend server bound to all LAN interfaces (`0.0.0.0:8000`):
   ```powershell
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
   Open `http://localhost:8000/docs` in your laptop browser to confirm the interactive FastAPI documentation loads.

---

## 3. Find Laptop IP & Allow Windows Firewall

1. In a second PowerShell window, run:
   ```powershell
   ipconfig
   ```
   Find your Wi-Fi adapter's **IPv4 Address** (for example `192.168.1.42`).

2. Allow **Python** (`.venv\Scripts\python.exe`) and **Node.js** through **Windows Defender Firewall** on **Private networks** when prompted (or add inbound rules for TCP port `8000` and `8081` on Private networks).

3. **Verify from your Samsung M32 first:**
   Open Chrome on your phone and visit:
   ```text
   http://192.168.1.42:8000/api/v1/health
   ```
   You should see `{"status":"ok","version":"0.1.0"}` before opening the mobile app.

---

## 4. Mobile App Setup (Expo Go)

1. Configure the API URL in `mobile/.env`:
   ```powershell
   cd mobile
   Copy-Item .env.example .env
   ```
   Edit `mobile\.env` and set your laptop's IPv4 address:
   ```env
   EXPO_PUBLIC_API_URL=http://192.168.1.42:8000
   ```

2. Install dependencies and start Expo:
   ```powershell
   npm install
   npx expo start
   ```

3. Open **Expo Go** on your Samsung Galaxy M32 and scan the QR code shown in PowerShell.

---

## 5. If Your Wi-Fi Isolates Devices (AP Isolation / College or Cafe Wi-Fi)

If your phone cannot reach `http://<LAPTOP_IP>:8000/api/v1/health` over Wi-Fi:
1. Start Expo with a tunnel:
   ```powershell
   npx expo start --tunnel
   ```
2. Expose port `8000` with a temporary HTTPS tunnel (for example `cloudflared tunnel --url http://localhost:8000` or `ngrok http 8000`) and put that `https://...` tunnel URL into `mobile/.env` as `EXPO_PUBLIC_API_URL`, then restart `npx expo start --tunnel`.

---

## 6. Running Tests

```powershell
# Backend tests (from repo root or backend/)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Mobile typecheck & unit tests
cd mobile
npm run typecheck
npm test
```
