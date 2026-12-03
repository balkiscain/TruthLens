"""Tests for the Step 1 foundation endpoints (Spec Map: docs.backend.*_req)."""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


# health_req TC1 (R1)
def test_health_returns_ok() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == settings.app_name


# analyze_req TC1 (R1): valid text -> clearly marked placeholder
def test_analyze_valid_text_returns_placeholder() -> None:
    text = "Scientists have discovered a new technology."
    response = client.post("/api/analyze", json={"text": text})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "placeholder"
    assert body["text_length"] == len(text)
    assert "not implemented" in body["message"].lower()


# analyze_req TC2 (R2): empty text rejected
def test_analyze_rejects_empty_text() -> None:
    response = client.post("/api/analyze", json={"text": ""})
    assert response.status_code == 422


# analyze_req TC3 (R2): whitespace-only text rejected
def test_analyze_rejects_whitespace_only_text() -> None:
    response = client.post("/api/analyze", json={"text": "   \n\t  "})
    assert response.status_code == 422


# analyze_req TC4 (R3) / config_req TC1 (R1): configurable max length enforced
def test_analyze_rejects_text_over_max_length(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "max_text_length", 50)
    response = client.post("/api/analyze", json={"text": "a" * 51})
    assert response.status_code == 422
    assert "maximum allowed length" in response.text


# config_req TC2 (R2): CORS allows the configured origins
def test_cors_allows_configured_origin() -> None:
    origin = "http://localhost:3000"
    response = client.get("/api/health", headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin
