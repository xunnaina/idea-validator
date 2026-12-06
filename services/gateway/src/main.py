"""M1 API Gateway: single public entrance with rate limiting, validation, and routing."""
from __future__ import annotations

import os
import time
from collections import defaultdict
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

app = FastAPI(title="gateway", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

PROFILE_URL = os.getenv("PROFILE_URL", "http://profile:8000")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8000")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://agentops:8000")
RATE_LIMIT_RPM = int(os.getenv("GATEWAY_RATE_LIMIT_RPM", "120"))

_ip_hits: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = [t for t in _ip_hits[ip] if now - t < 60.0]
    if len(window) >= RATE_LIMIT_RPM:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    window.append(now)
    _ip_hits[ip] = window


def _proxy_post(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=20.0) as client:
            r = client.post(url, json=payload)
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail=r.text)
            return r.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Downstream error: {exc}") from exc


def _proxy_get(url: str, params: dict[str, Any] | None = None) -> Any:
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(url, params=params)
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail=r.text)
            return r.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Downstream error: {exc}") from exc


class AuthIn(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=4)
    name: str = ""


class DiscoverIn(BaseModel):
    user_id: str = "u_demo"
    niche: str = Field(min_length=1, max_length=64)
    profile: dict[str, Any] | None = None
    deep_search: bool = False


class ValidateIn(BaseModel):
    user_id: str = "u_demo"
    idea_id: str | None = None
    idea_title: str = Field(min_length=2, max_length=120)
    idea_summary: str = ""
    profile: dict[str, Any] | None = None
    evidence: list[dict[str, Any]] | None = None
    deep_search: bool = False


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready")
def ready() -> dict[str, Any]:
    deps = {}
    for name, url in [("profile", PROFILE_URL), ("orchestrator", ORCHESTRATOR_URL)]:
        try:
            with httpx.Client(timeout=2.0) as client:
                r = client.get(f"{url}/ready")
                deps[name] = r.status_code == 200
        except httpx.HTTPError:
            deps[name] = False
    return {"status": "ready" if all(deps.values()) else "degraded", "dependencies": deps}


@app.post("/auth/register")
def register(body: AuthIn, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    return _proxy_post(f"{PROFILE_URL}/auth/register", body.model_dump())


@app.post("/auth/login")
def login(body: AuthIn, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    return _proxy_post(f"{PROFILE_URL}/auth/login", body.model_dump())

@app.get("/profile")
def get_default_profile(request: Request, user_id: str = "u_demo") -> dict[str, Any]:
    _check_rate_limit(request)
    return _proxy_get(f"{PROFILE_URL}/profile/{user_id}")


@app.put("/profile")
def put_default_profile(request: Request, body: dict[str, Any], user_id: str = "u_demo") -> dict[str, Any]:
    _check_rate_limit(request)
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.put(f"{PROFILE_URL}/profile/{user_id}", json=body)
            if r.status_code >= 400:
                raise HTTPException(status_code=r.status_code, detail=r.text)
            return r.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Profile error: {exc}") from exc


@app.get("/profile/{user_id}")
def get_profile(user_id: str, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    return _proxy_get(f"{PROFILE_URL}/profile/{user_id}")


@app.put("/profile/{user_id}")
def put_profile(user_id: str, body: dict[str, Any], request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    try:
        with httpx.Client(timeout=10.0) as client:
            r = client.put(f"{PROFILE_URL}/profile/{user_id}", json=body)
            return r.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Profile error: {exc}") from exc


@app.post("/discover")
def discover(body: DiscoverIn, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    return _proxy_post(f"{ORCHESTRATOR_URL}/discover", body.model_dump())


@app.post("/validate")
def validate(body: ValidateIn, request: Request) -> dict[str, Any]:
    _check_rate_limit(request)
    return _proxy_post(f"{ORCHESTRATOR_URL}/validate", body.model_dump())


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    return _proxy_get(f"{ORCHESTRATOR_URL}/runs/{run_id}")


@app.get("/runs/{run_id}/events")
def run_events(run_id: str) -> StreamingResponse:
    def _stream() -> Any:
        try:
            with (
                httpx.Client(timeout=30.0) as client,
                client.stream("GET", f"{ORCHESTRATOR_URL}/runs/{run_id}/events") as resp,
            ):
                yield from resp.iter_text()
        except httpx.HTTPError:
            yield "data: {\"error\": \"stream unavailable\"}\n\n"

    return StreamingResponse(_stream(), media_type="text/event-stream")


@app.post("/runs/{run_id}/answer")
def answer(run_id: str, body: dict[str, Any]) -> dict[str, Any]:
    return _proxy_post(f"{ORCHESTRATOR_URL}/runs/{run_id}/answer", body)


@app.post("/runs/{run_id}/approve")
def approve(run_id: str, body: dict[str, Any]) -> dict[str, Any]:
    return _proxy_post(f"{ORCHESTRATOR_URL}/runs/{run_id}/approve", body)


@app.post("/ideas/{run_id}/challenge")
def challenge(run_id: str, body: dict[str, Any]) -> dict[str, Any]:
    return _proxy_post(f"{ORCHESTRATOR_URL}/runs/{run_id}/challenge", body)


@app.post("/ideas/{run_id}/whatif")
def whatif(run_id: str, body: dict[str, Any]) -> dict[str, Any]:
    return _proxy_post(f"{ORCHESTRATOR_URL}/runs/{run_id}/whatif", body)


@app.get("/ideas")
def list_ideas(user_id: str | None = None) -> list[dict[str, Any]]:
    params = {"user_id": user_id} if user_id else None
    return _proxy_get(f"{PROFILE_URL}/ideas", params=params)


@app.get("/ideas/{idea_id}/versions")
def idea_versions(idea_id: str) -> list[dict[str, Any]]:
    return _proxy_get(f"{PROFILE_URL}/ideas/{idea_id}/versions")


@app.get("/compare")
def compare_ideas(idea_a: str, idea_b: str) -> dict[str, Any]:
    va = _proxy_get(f"{PROFILE_URL}/ideas/{idea_a}/versions")
    vb = _proxy_get(f"{PROFILE_URL}/ideas/{idea_b}/versions")
    return {
        "idea_a": va[-1] if va else None,
        "idea_b": vb[-1] if vb else None,
    }


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    try:
        with httpx.Client(timeout=5.0) as client:
            r = client.get(f"{AGENTOPS_URL}/metrics")
            if r.status_code == 200:
                return r.text
    except httpx.HTTPError:
        pass
    return "# AgentOps metrics unavailable\n"
