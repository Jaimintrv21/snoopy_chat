from __future__ import annotations

import logging
from typing import Optional

from pymongo import AsyncMongoClient
from pymongo.errors import ConnectionFailure, ServerSelectionTimeoutError

log = logging.getLogger(__name__)


class MongoDB:
    def __init__(self, uri: str = "mongodb://127.0.0.1:27017", db_name: str = "snoopychat"):
        self._uri = uri
        self._db_name = db_name
        self._client: Optional[AsyncMongoClient] = None

    async def connect(self) -> bool:
        try:
            self._client = AsyncMongoClient(
                self._uri,
                serverSelectionTimeoutMS=3000,
                connectTimeoutMS=3000,
            )
            await self._client.admin.command("ping")
            log.info("MongoDB connected", extra={"component": "database", "event": "mongo_connect"})
            await self._ensure_indexes()
            return True
        except (ConnectionFailure, ServerSelectionTimeoutError) as e:
            log.warning("MongoDB unavailable: %s", e, extra={"component": "database", "event": "mongo_fail"})
            self._client = None
            return False

    async def _ensure_indexes(self) -> None:
        db = self.db
        await db.users.create_index("username", unique=True)
        await db.users.create_index("role")
        await db.users.create_index("status")
        await db.chats.create_index([("user_id", 1), ("updated_at", -1)])
        await db.chats.create_index([("user_id", 1), ("project_id", 1)])
        await db.chats.create_index([("user_id", 1), ("pinned", -1)])
        await db.messages.create_index([("chat_id", 1), ("created_at", 1)])
        await db.messages.create_index("user_id")
        await db.activity_events.create_index([("user_id", 1), ("created_at", -1)])
        await db.activity_events.create_index("event_type")
        await db.heartbeats.create_index([("user_id", 1), ("session_id", 1)])
        await db.heartbeats.create_index("last_seen", expireAfterSeconds=120)
        await db.login_attempts.create_index("username")
        await db.login_attempts.create_index("attempted_at", expireAfterSeconds=300)
        await db.connectors.create_index("ip", unique=True)
        await db.ratings.create_index([("user_id", 1), ("message_id", 1)])
        await db.logs.create_index([("ts", -1)])
        await db.logs.create_index("level")
        await db.logs.create_index("component")

    @property
    def db(self):
        if not self._client:
            raise RuntimeError("MongoDB not connected")
        return self._client[self._db_name]

    @property
    def is_connected(self) -> bool:
        return self._client is not None

    async def health_check(self) -> dict:
        if not self._client:
            return {"status": "disconnected", "ok": False}
        try:
            await self._client.admin.command("ping")
            return {"status": "connected", "ok": True}
        except Exception as e:
            return {"status": "error", "ok": False, "error": str(e)}

    async def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None
