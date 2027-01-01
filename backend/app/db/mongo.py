"""Async Motor MongoDB client lifecycle and TRD §14 index setup."""

from __future__ import annotations

from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING


class MongoManager:
    """Manages the Motor client and database reference."""

    def __init__(self) -> None:
        self.client: AsyncIOMotorClient | None = None
        self.db: AsyncIOMotorDatabase | None = None

    async def connect(self, uri: str, db_name: str) -> AsyncIOMotorDatabase:
        """Connect to MongoDB and ensure required indexes exist."""
        self.client = AsyncIOMotorClient(uri)
        self.db = self.client[db_name]
        await ensure_indexes(self.db)
        return self.db

    async def close(self) -> None:
        """Close the Motor client if open."""
        if self.client is not None:
            self.client.close()
            self.client = None
            self.db = None


async def ensure_indexes(db: Any) -> None:
    """Create all MongoDB indexes defined in TRD §14."""
    await db["users"].create_index([("user_id", ASCENDING)], unique=True)
    await db["consents"].create_index([("user_id", ASCENDING)], unique=True)
    await db["sessions"].create_index(
        [("user_id", ASCENDING), ("started_at", ASCENDING)]
    )
    await db["emotion_events"].create_index(
        [("user_id", ASCENDING), ("ts", ASCENDING)]
    )
    await db["emotion_events"].create_index([("event_id", ASCENDING)], unique=True)
    await db["interventions"].create_index(
        [("user_id", ASCENDING), ("started_at", ASCENDING)]
    )
    await db["preferences"].create_index([("user_id", ASCENDING)], unique=True)
    await db["tracks"].create_index([("track_id", ASCENDING)], unique=True)
