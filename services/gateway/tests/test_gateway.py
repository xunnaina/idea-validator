"""Component tests for M1 API Gateway."""
from fastapi.testclient import TestClient
from src.main import app


def test_gateway_health_and_validation():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    # Short title fails Pydantic input validation
    bad = client.post("/validate", json={"idea_title": "a"})
    assert bad.status_code == 422
