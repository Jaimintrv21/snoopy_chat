from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId

from ...domain.interfaces import ActivityLog
from .mongodb import MongoDB

log = logging.getLogger(__name__)


class MongoActivityLog(ActivityLog):
    def __init__(self, db: MongoDB):
        self._db = db

    async def record_event(self, user_id: str, event_type: str,
                           details: dict | None = None, ip: str = "") -> str:
        doc = {
            "user_id": user_id,
            "event_type": event_type,
            "details": details or {},
            "ip": ip,
            "created_at": datetime.now(timezone.utc),
        }
        result = await self._db.db.activity_events.insert_one(doc)
        return str(result.inserted_id)

    async def heartbeat(self, user_id: str, session_id: str) -> None:
        now = datetime.now(timezone.utc)
        await self._db.db.heartbeats.update_one(
            {"user_id": user_id, "session_id": session_id},
            {"$set": {"last_seen": now, "user_id": user_id, "session_id": session_id}},
            upsert=True,
        )
        await self._db.db.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"last_active": now}},
        )

    async def get_online_users(self) -> list[dict]:
        cursor = self._db.db.heartbeats.find({})
        users = []
        async for doc in cursor:
            users.append({
                "user_id": doc["user_id"],
                "session_id": doc["session_id"],
                "last_seen": doc["last_seen"].isoformat(),
            })
        return users

    async def get_user_activity(self, user_id: str,
                                 start: Optional[datetime] = None,
                                 end: Optional[datetime] = None) -> dict:
        query: dict = {"user_id": user_id}
        if start or end:
            date_filter = {}
            if start:
                date_filter["$gte"] = start
            if end:
                date_filter["$lte"] = end
            query["created_at"] = date_filter

        events = []
        cursor = (self._db.db.activity_events.find(query)
                  .sort("created_at", -1).limit(1000))
        async for doc in cursor:
            doc["id"] = str(doc.pop("_id"))
            doc["created_at"] = doc["created_at"].isoformat()
            events.append(doc)

        return {"user_id": user_id, "events": events, "count": len(events)}

    async def get_active_sessions(self, user_id: str) -> list[dict]:
        cursor = self._db.db.heartbeats.find({"user_id": user_id})
        sessions = []
        async for doc in cursor:
            sessions.append({
                "session_id": doc["session_id"],
                "last_seen": doc["last_seen"].isoformat(),
            })
        return sessions

    async def end_session(self, user_id: str, session_id: str = "") -> None:
        query: dict = {"user_id": user_id}
        if session_id:
            query["session_id"] = session_id
        await self._db.db.heartbeats.delete_many(query)
