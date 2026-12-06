"""Tests for M2 Profile, Session, and Cache service."""
from fastapi.testclient import TestClient
from src.main import app


def test_register_login_and_profile_versioning():
    client = TestClient(app)
    reg = client.post("/auth/register", json={"email": "s1@nu.edu.pk", "password": "secret"})
    assert reg.status_code == 200
    uid = reg.json()["user_id"]

    login = client.post("/auth/login", json={"email": "s1@nu.edu.pk", "password": "secret"})
    assert login.status_code == 200
    assert login.json()["user_id"] == uid

    p1 = client.get(f"/profile/{uid}").json()
    assert p1["profile_version"] == 1

    p2 = client.put(f"/profile/{uid}", json={"hours_per_week": 25, "goal": "startup"}).json()
    assert p2["profile_version"] == 2
    assert p2["hours_per_week"] == 25


def test_cache_includes_profile_and_rubric_versions():
    client = TestClient(app)
    client.put(
        "/cache/verdict",
        json={"idea_id": "i1", "profile_version": 1, "rubric_version": "r1", "data": {"verdict": "GO"}},
    )
    hit = client.get("/cache/verdict?idea_id=i1&profile_version=1&rubric_version=r1").json()
    assert hit["cache_hit"] is True

    miss = client.get("/cache/verdict?idea_id=i1&profile_version=2&rubric_version=r1").json()
    assert miss["cache_hit"] is False
