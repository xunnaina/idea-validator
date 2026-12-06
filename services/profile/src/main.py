"""M2 Profile, Session, and Cache HTTP routes."""
from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .repositories import ProfileRepository
from .services import ProfileService

app = FastAPI(title="profile", version="1.0.0")
_repo = ProfileRepository()
_svc = ProfileService(_repo)


class AuthIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=4, max_length=128)
    name: str = ""


class ProfileUpdateIn(BaseModel):
    skills: list[str] | None = None
    hours_per_week: int | None = Field(default=None, ge=1, le=168)
    weeks_available: int | None = Field(default=None, ge=1, le=104)
    team_size: int | None = Field(default=None, ge=1, le=100)
    compute: str | None = None
    goal: str | None = None
    interests: list[str] | None = None


class IdeaVersionIn(BaseModel):
    user_id: str
    idea_id: str
    title: str
    description: str = ""
    verdict: dict[str, Any] = Field(default_factory=dict)


class CachePutIn(BaseModel):
    idea_id: str
    profile_version: int
    rubric_version: str
    data: dict[str, Any]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, str]:
    if not _repo.is_ready():
        raise HTTPException(status_code=503, detail="Database not ready")
    return {"status": "ready"}


@app.post("/auth/register")
def register(body: AuthIn) -> dict[str, Any]:
    try:
        return _svc.register(body.email, body.password, body.name)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/auth/login")
def login(body: AuthIn) -> dict[str, Any]:
    try:
        return _svc.login(body.email, body.password)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.get("/profile/{user_id}")
def get_profile(user_id: str) -> dict[str, Any]:
    return _svc.get_profile(user_id)


@app.put("/profile/{user_id}")
def update_profile(user_id: str, body: ProfileUpdateIn) -> dict[str, Any]:
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    return _svc.update_profile(user_id, updates)


@app.get("/ideas")
def list_ideas(user_id: str | None = None) -> list[dict[str, Any]]:
    return _repo.list_ideas(user_id)


@app.post("/ideas/versions")
def add_idea_version(body: IdeaVersionIn) -> dict[str, Any]:
    return _svc.save_idea_version(
        body.user_id, body.idea_id, body.title, body.description, body.verdict
    )


@app.get("/ideas/{idea_id}/versions")
def get_idea_versions(idea_id: str) -> list[dict[str, Any]]:
    return _repo.get_versions(idea_id)


@app.get("/cache/verdict")
def get_cached_verdict(
    idea_id: str, profile_version: int, rubric_version: str
) -> dict[str, Any]:
    return _svc.get_cached_verdict(idea_id, profile_version, rubric_version)


@app.put("/cache/verdict")
def put_cached_verdict(body: CachePutIn) -> dict[str, Any]:
    return _svc.set_cached_verdict(
        body.idea_id, body.profile_version, body.rubric_version, body.data
    )
