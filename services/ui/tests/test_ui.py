"""Component tests for M1 Web UI."""
from fastapi.testclient import TestClient
from src.main import app


def test_ui_serves_html_and_runtime_config(monkeypatch):
    monkeypatch.setenv("API_BASE_URL", "https://api.example.local")
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    cfg = client.get("/config.js")
    assert cfg.status_code == 200
    assert "https://api.example.local" in cfg.text
    html = client.get("/")
    assert html.status_code == 200
    assert "Verdict Card" in html.text
