"""Async database repositories for AURA collections (TRD §14)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

USER_SCOPED_COLLECTIONS: tuple[str, ...] = (
    "users",
    "consents",
    "sessions",
    "emotion_events",
    "interventions",
    "preferences",
)


class AuraRepository:
    """Repository wrapping MongoDB (or an async-compatible fake DB for tests)."""

    def __init__(self, db: Any) -> None:
        self.db = db

    async def create_user_bundle(
        self,
        user_doc: dict[str, Any],
        consent_doc: dict[str, Any],
        pref_doc: dict[str, Any],
    ) -> None:
        """Insert initial user, consent, and preference documents."""
        await self.db["users"].insert_one(user_doc)
        await self.db["consents"].insert_one(consent_doc)
        await self.db["preferences"].insert_one(pref_doc)

    async def get_user(self, user_id: str) -> dict[str, Any] | None:
        """Fetch a user document by user_id."""
        return await self.db["users"].find_one({"user_id": user_id})

    async def get_consents(self, user_id: str) -> dict[str, Any] | None:
        """Fetch a user's consent document."""
        return await self.db["consents"].find_one({"user_id": user_id})

    async def update_consents(
        self,
        user_id: str,
        consents: dict[str, bool],
    ) -> dict[str, Any] | None:
        """Update sensor/research consents for a user."""
        now = datetime.now(UTC)
        payload = {**consents, "updated_at": now}
        await self.db["consents"].update_one(
            {"user_id": user_id},
            {"$set": payload},
        )
        return await self.get_consents(user_id)

    async def update_settings(
        self,
        user_id: str,
        region: str | None = None,
        gate_override: float | None = None,
    ) -> dict[str, Any] | None:
        """Update user region and/or confidence gate override."""
        updates: dict[str, Any] = {}
        if region is not None:
            updates["region"] = region
        if gate_override is not None:
            updates["gate"] = gate_override
        if updates:
            await self.db["users"].update_one(
                {"user_id": user_id},
                {"$set": updates},
            )
        return await self.get_user(user_id)

    async def ensure_session(self, user_id: str, session_id: str) -> None:
        """Create a session document if it does not already exist."""
        existing = await self.db["sessions"].find_one(
            {"session_id": session_id, "user_id": user_id}
        )
        if existing is None:
            now = datetime.now(UTC)
            await self.db["sessions"].insert_one(
                {
                    "session_id": session_id,
                    "user_id": user_id,
                    "started_at": now,
                    "created_at": now,
                }
            )

    async def insert_emotion_event(self, event_doc: dict[str, Any]) -> None:
        """Store a derived emotion event (never raw media)."""
        await self.db["emotion_events"].insert_one(event_doc)

    async def delete_all_user_data(self, user_id: str) -> None:
        """Delete all documents belonging to user_id across all collections."""
        for name in USER_SCOPED_COLLECTIONS:
            await self.db[name].delete_many({"user_id": user_id})
