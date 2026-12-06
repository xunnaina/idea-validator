"""M2 Services: auth, profile versioning, idea history, and version-aware caching."""
from __future__ import annotations

import hashlib
import hmac
import os
import uuid
from datetime import UTC, datetime
from typing import Any

from .repositories import ProfileRepository

AUTH_SECRET = os.getenv("AUTH_SECRET", "dev-secret-change-in-k8s")


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 10000).hex()


def _make_token(user_id: str) -> str:
    sig = hmac.new(AUTH_SECRET.encode(), user_id.encode(), hashlib.sha256).hexdigest()[:24]
    return f"{user_id}.{sig}"


def cache_key(idea_id: str, profile_version: int, rubric_version: str) -> str:
    """Cache keys include profile and rubric versions so rule/profile changes bust cache."""
    return f"verdict:{idea_id}:pv{profile_version}:rv{rubric_version}"


class ProfileService:
    def __init__(self, repo: ProfileRepository) -> None:
        self.repo = repo

    def register(self, email: str, password: str, name: str = "") -> dict[str, Any]:
        if self.repo.get_user_by_email(email):
            raise ValueError("Email already registered")
        user_id = f"u_{uuid.uuid4().hex[:8]}"
        salt = uuid.uuid4().hex[:12]
        user = {
            "user_id": user_id,
            "email": email,
            "name": name or email.split("@")[0],
            "salt": salt,
            "password_hash": _hash_password(password, salt),
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.repo.create_user(user)
        default_profile = {
            "user_id": user_id,
            "profile_version": 1,
            "skills": ["python"],
            "hours_per_week": 10,
            "weeks_available": 12,
            "team_size": 1,
            "compute": "laptop",
            "goal": "portfolio",
            "interests": ["devtools"],
        }
        self.repo.upsert_profile(user_id, default_profile)
        return {"user_id": user_id, "token": _make_token(user_id), "profile": default_profile}

    def login(self, email: str, password: str) -> dict[str, Any]:
        user = self.repo.get_user_by_email(email)
        if not user:
            raise ValueError("Invalid credentials")
        if _hash_password(password, user["salt"]) != user["password_hash"]:
            raise ValueError("Invalid credentials")
        return {"user_id": user["user_id"], "token": _make_token(user["user_id"])}

    def get_profile(self, user_id: str) -> dict[str, Any]:
        profile = self.repo.get_profile(user_id)
        if not profile:
            profile = {
                "user_id": user_id,
                "profile_version": 1,
                "skills": ["python", "react"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "laptop",
                "goal": "portfolio",
                "interests": ["education"],
            }
            self.repo.upsert_profile(user_id, profile)
        return profile

    def update_profile(self, user_id: str, updates: dict[str, Any]) -> dict[str, Any]:
        existing = self.get_profile(user_id)
        merged = {**existing, **updates, "user_id": user_id}
        merged["profile_version"] = int(existing.get("profile_version", 1)) + 1
        return self.repo.upsert_profile(user_id, merged)

    def save_idea_version(
        self,
        user_id: str,
        idea_id: str,
        title: str,
        description: str,
        verdict_data: dict[str, Any],
    ) -> dict[str, Any]:
        existing_versions = self.repo.get_versions(idea_id)
        next_ver = len(existing_versions) + 1
        record = {
            "idea_id": idea_id,
            "user_id": user_id,
            "version": next_ver,
            "title": title,
            "description": description,
            "verdict": verdict_data,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.repo.save_idea({
            "idea_id": idea_id,
            "user_id": user_id,
            "title": title,
            "latest_version": next_ver,
            "latest_verdict": verdict_data.get("verdict"),
            "latest_score": verdict_data.get("score"),
        })
        return self.repo.add_version(idea_id, record)

    def get_cached_verdict(
        self, idea_id: str, profile_version: int, rubric_version: str
    ) -> dict[str, Any]:
        key = cache_key(idea_id, profile_version, rubric_version)
        hit = self.repo.get_cached(key)
        return {"cache_hit": hit is not None, "cache_key": key, "data": hit}

    def set_cached_verdict(
        self, idea_id: str, profile_version: int, rubric_version: str, data: dict[str, Any]
    ) -> dict[str, Any]:
        key = cache_key(idea_id, profile_version, rubric_version)
        self.repo.set_cached(key, data)
        return {"cache_key": key, "stored": True}
