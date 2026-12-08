"""Phase A tests: health and size-chart endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    """GET /api/v1/health returns ok and version."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert isinstance(data["version"], str)
    assert len(data["version"]) > 0


def test_size_chart_endpoint() -> None:
    """GET /api/v1/size-chart returns all 12 exact sizes with string labels."""
    response = client.get("/api/v1/size-chart")
    assert response.status_code == 200
    data = response.json()
    sizes = data["sizes"]
    assert len(sizes) == 12
    assert sizes[0] == {"label": "0", "width_mm": 13.0}
    assert sizes[-1] == {"label": "11", "width_mm": 6.0}
    assert "between_rule" in data
