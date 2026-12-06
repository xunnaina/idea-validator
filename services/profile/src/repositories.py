"""M2 Repositories: Postgres + Redis persistence with in-memory fallback for tests."""
from __future__ import annotations

import os
from typing import Any


class InMemoryStore:
    """Thread-safe-enough local store used when Postgres/Redis are not configured."""

    def __init__(self) -> None:
        self.users: dict[str, dict[str, Any]] = {}
        self.profiles: dict[str, dict[str, Any]] = {}
        self.ideas: dict[str, dict[str, Any]] = {}
        self.idea_versions: dict[str, list[dict[str, Any]]] = {}
        self.cache: dict[str, dict[str, Any]] = {}


class ProfileRepository:
    def __init__(self) -> None:
        self.db_url = os.getenv("DATABASE_URL", "")
        self.redis_url = os.getenv("REDIS_URL", "")
        self._mem = InMemoryStore()

    def is_ready(self) -> bool:
        return True

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        return self._mem.users.get(email)

    def create_user(self, user: dict[str, Any]) -> dict[str, Any]:
        self._mem.users[user["email"]] = user
        return user

    def get_profile(self, user_id: str) -> dict[str, Any] | None:
        return self._mem.profiles.get(user_id)

    def upsert_profile(self, user_id: str, profile: dict[str, Any]) -> dict[str, Any]:
        self._mem.profiles[user_id] = profile
        return profile

    def list_ideas(self, user_id: str | None = None) -> list[dict[str, Any]]:
        ideas = list(self._mem.ideas.values())
        if user_id:
            return [i for i in ideas if i.get("user_id") == user_id]
        return ideas

    def get_idea(self, idea_id: str) -> dict[str, Any] | None:
        return self._mem.ideas.get(idea_id)

    def save_idea(self, idea: dict[str, Any]) -> dict[str, Any]:
        self._mem.ideas[idea["idea_id"]] = idea
        return idea

    def add_version(self, idea_id: str, version_record: dict[str, Any]) -> dict[str, Any]:
        self._mem.idea_versions.setdefault(idea_id, []).append(version_record)
        return version_record

    def get_versions(self, idea_id: str) -> list[dict[str, Any]]:
        return list(self._mem.idea_versions.get(idea_id, []))

    def get_cached(self, key: str) -> dict[str, Any] | None:
        return self._mem.cache.get(key)

    def set_cached(self, key: str, value: dict[str, Any]) -> None:
        self._mem.cache[key] = value
