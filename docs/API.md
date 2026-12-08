# API Reference — Nang Size Detector

- **Base Path:** `/api/v1`
- **CORS:** Restricted to origins listed in `ALLOWED_ORIGINS` (in `backend/.env`).
- **Upload Limit:** `MAX_UPLOAD_MB` (default `10` MB) -> exceeds limit returns `413`.
- **Accepted Image Formats:** `image/jpeg` and `image/png` (validated by decoding bytes, not file extension) -> invalid/unsupported returns `422`.
- **Rate Limit:** `RATE_LIMIT` (default `30/minute` per IP via `slowapi`) -> exceeded returns `429`.

---

## Endpoints

### 1. `GET /api/v1/health`
Returns server status and version.

**Response `200 OK`:**
```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

---

### 2. `GET /api/v1/size-chart`
Returns the active press-on size chart (`"0"`–`"11"`) and the between-size boundary rule.

**Response `200 OK`:**
```json
{
  "sizes": [
    {"label": "0", "width_mm": 13.0},
    {"label": "1", "width_mm": 12.0}
  ],
  "between_rule": {
    "formula": "margin = min(0.3 mm, 0.25 x smaller adjacent step)",
    "max_margin_mm": 0.3,
    "step_fraction": 0.25,
    "out_of_range_margin_mm": 0.5,
    "tie_breaker": "wider",
    "between_sizes_recommendation": "wider"
  }
}
```

---

### 3. `POST /api/v1/measure`
Measure nail widths from an uploaded photo (`multipart/form-data`).

**Form Fields:**
- `image` (file, required): JPEG or PNG photo (`<= 10 MB`).
- `hand` (string, required): `"left"` or `"right"`.
- `photo_type` (string, required): `"fingers"` (returns index, middle, ring, little) or `"thumb"` (returns thumb only).
- `debug` (bool, optional, default `false`): Saves debug overlay to `data/debug/` **only when `APP_ENV=dev`**.

**Response `200 OK` (`status: "ok"`):**
```json
{
  "status": "ok",
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "hand": "left",
  "photo_type": "fingers",
  "scale": {"px_per_mm": 10.0, "note_aspect_error_pct": 1.2},
  "fingers": [
    {
      "finger": "index",
      "raw_width_mm": 10.2,
      "width_mm": 10.2,
      "size": "4",
      "alt_size": null,
      "between_sizes": false,
      "out_of_range": null,
      "confidence": 0.86,
      "needs_review": false
    }
  ],
  "quality": {
    "blur_score": 140.2,
    "brightness": 128.0,
    "glare_pct": 0.4,
    "note_visible": true,
    "hand_detected": true
  },
  "warnings": [],
  "message": ""
}
```

**Response `200 OK` (`status: "retake"`):**
```json
{
  "status": "retake",
  "request_id": "550e8400-e29b-41d4-a716-446655440001",
  "reason_code": "NOTE_PARTIAL",
  "message": "The note is cut off. Move it fully into the frame and retake."
}
```

**Retake `reason_code` values:**
- `IMAGE_BLURRY`
- `TOO_DARK`
- `TOO_BRIGHT`
- `GLARE`
- `NOTE_NOT_FOUND`
- `NOTE_PARTIAL`
- `NOTE_DISTORTED`
- `HAND_NOT_FOUND`
- `FINGERS_MISSING`

**Error Responses:**
- `413 Payload Too Large`: File exceeds `MAX_UPLOAD_MB`.
- `422 Unprocessable Entity`: Invalid form fields, non-JPEG/PNG MIME type, or corrupt/undecodable image bytes.
- `429 Too Many Requests`: Rate limit exceeded.
- `500 Internal Server Error`: Generic error message (`{"detail": "An internal error occurred. Please try again."}`); full trace logged server-side only.

---

### 4. `POST /api/v1/feedback`
Log customer size adjustments (no photos or PII).

**JSON Body:**
```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "adjustments": [
    {"finger": "index", "hand": "left", "from": "4", "to": "5"}
  ]
}
```
**Response:** `204 No Content`.

---

### 5. `POST /api/v1/measure-manual` (Feature-Flagged Fallback)
Enabled only when `ENABLE_MANUAL_FALLBACK=true`. Accepts `image`, `hand`, `photo_type`, and `points_json` (`[{"finger": "thumb", "p1": [x1, y1], "p2": [x2, y2]}]`) to compute widths from user-tapped nail edges using the detected Rs 5 note homography.
