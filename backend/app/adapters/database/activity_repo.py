from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId

from ...domain.interfaces import ActivityLog
from .mongodb import MongoDB

log = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = 30  # seconds
ACTIVE_THRESHOLD = 120  # 2 minutes — user considered idle after this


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

    async def record_heartbeat_tick(self, user_id: str, session_id: str, tab_id: str) -> None:
        now = datetime.now(timezone.utc)
        await self._db.db.activity_ticks.insert_one({
            "user_id": user_id,
            "session_id": session_id,
            "tab_id": tab_id,
            "ts": now,
        })

    async def get_active_time(self, user_id: str,
                              start: Optional[datetime] = None,
                              end: Optional[datetime] = None) -> dict:
        query: dict = {"user_id": user_id}
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        if date_filter:
            query["ts"] = date_filter

        ticks: list[datetime] = []
        cursor = self._db.db.activity_ticks.find(query).sort("ts", 1)
        async for doc in cursor:
            ticks.append(doc["ts"])

        if not ticks:
            return {"total_seconds": 0, "sessions": [], "daily": {}}

        # Deduplicate overlapping tabs: merge ticks within HEARTBEAT_INTERVAL
        merged = _merge_ticks(ticks)
        total_seconds = sum(s["duration"] for s in merged)

        daily: dict[str, float] = {}
        for s in merged:
            day = s["start"].strftime("%Y-%m-%d")
            daily[day] = daily.get(day, 0) + s["duration"]

        return {
            "total_seconds": total_seconds,
            "sessions": [
                {"start": s["start"].isoformat(), "end": s["end"].isoformat(), "duration": s["duration"]}
                for s in merged[-100:]
            ],
            "daily": daily,
        }

    async def get_stats(self, start: Optional[datetime] = None,
                        end: Optional[datetime] = None) -> dict:
        now = datetime.now(timezone.utc)
        threshold = now - timedelta(seconds=ACTIVE_THRESHOLD)

        online_cursor = self._db.db.heartbeats.find({"last_seen": {"$gte": threshold}})
        online_ids: set[str] = set()
        async for doc in online_cursor:
            online_ids.add(doc["user_id"])

        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = today_start - timedelta(days=7)
        month_start = today_start - timedelta(days=30)

        def _build_query(since: datetime) -> dict:
            q: dict = {"created_at": {"$gte": since}}
            if end:
                q["created_at"]["$lte"] = end
            return q

        active_today = await self._db.db.activity_events.distinct("user_id", _build_query(today_start))
        active_7d = await self._db.db.activity_events.distinct("user_id", _build_query(week_start))
        active_30d = await self._db.db.activity_events.distinct("user_id", _build_query(month_start))

        total_users = await self._db.db.users.count_documents({})

        return {
            "total_users": total_users,
            "online_now": len(online_ids),
            "active_today": len(active_today),
            "active_7d": len(active_7d),
            "active_30d": len(active_30d),
        }

    async def get_model_usage(self, start: Optional[datetime] = None,
                              end: Optional[datetime] = None) -> list[dict]:
        query: dict = {"event_type": "chat_message"}
        if start or end:
            date_filter: dict = {}
            if start:
                date_filter["$gte"] = start
            if end:
                date_filter["$lte"] = end
            query["created_at"] = date_filter

        pipeline = [
            {"$match": query},
            {"$group": {
                "_id": "$details.model",
                "count": {"$sum": 1},
                "prompt_tokens": {"$sum": {"$ifNull": ["$details.prompt_tokens", 0]}},
                "completion_tokens": {"$sum": {"$ifNull": ["$details.completion_tokens", 0]}},
            }},
            {"$sort": {"count": -1}},
        ]
        results = []
        cursor = await self._db.db.activity_events.aggregate(pipeline)
        async for doc in cursor:
            results.append({
                "model": doc["_id"] or "unknown",
                "requests": doc["count"],
                "prompt_tokens": doc["prompt_tokens"],
                "completion_tokens": doc["completion_tokens"],
            })
        return results

    async def get_activity_chart(self, start: Optional[datetime] = None,
                                 end: Optional[datetime] = None,
                                 interval: str = "day") -> list[dict]:
        now = datetime.now(timezone.utc)
        if not start:
            start = now - timedelta(days=30)
        if not end:
            end = now

        date_format = "%Y-%m-%d" if interval == "day" else "%Y-%m-%d %H:00"

        pipeline = [
            {"$match": {"created_at": {"$gte": start, "$lte": end}}},
            {"$group": {
                "_id": {"$dateToString": {"format": date_format, "date": "$created_at"}},
                "events": {"$sum": 1},
                "users": {"$addToSet": "$user_id"},
            }},
            {"$project": {
                "_id": 0,
                "date": "$_id",
                "events": 1,
                "active_users": {"$size": "$users"},
            }},
            {"$sort": {"date": 1}},
        ]
        results = []
        cursor = await self._db.db.activity_events.aggregate(pipeline)
        async for doc in cursor:
            results.append(doc)
        return results


def _merge_ticks(ticks: list[datetime]) -> list[dict]:
    if not ticks:
        return []

    gap = timedelta(seconds=HEARTBEAT_INTERVAL * 2)
    segments = []
    seg_start = ticks[0]
    seg_end = ticks[0]

    for t in ticks[1:]:
        if t - seg_end <= gap:
            seg_end = t
        else:
            duration = (seg_end - seg_start).total_seconds() + HEARTBEAT_INTERVAL
            segments.append({"start": seg_start, "end": seg_end, "duration": duration})
            seg_start = t
            seg_end = t

    duration = (seg_end - seg_start).total_seconds() + HEARTBEAT_INTERVAL
    segments.append({"start": seg_start, "end": seg_end, "duration": duration})
    return segments
