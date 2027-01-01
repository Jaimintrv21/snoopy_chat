from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_admin

log = logging.getLogger(__name__)


def _parse_time_range(request: Request) -> tuple[Optional[datetime], Optional[datetime]]:
    preset = request.query_params.get("preset", "")
    if preset:
        now = datetime.now(timezone.utc)
        end = now
        if preset == "today":
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        elif preset == "7d":
            start = now - timedelta(days=7)
        elif preset == "30d":
            start = now - timedelta(days=30)
        else:
            start = None
            end = None
        return start, end
    start_str = request.query_params.get("start", "")
    end_str = request.query_params.get("end", "")
    start = datetime.fromisoformat(start_str) if start_str else None
    end = datetime.fromisoformat(end_str) if end_str else None
    return start, end


@require_admin
async def analytics_overview(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    activity = request.app.state.activity_log
    db = request.app.state.db

    stats = await activity.get_stats(start, end)
    model_usage = await activity.get_model_usage(start, end)
    chart_data = await activity.get_activity_chart(start, end)

    total_model = sum(m["requests"] for m in model_usage)
    model_share = []
    for m in model_usage:
        pct = round(m["requests"] / total_model * 100, 1) if total_model else 0
        model_share.append({**m, "percent": pct})

    msg_col = db.db["messages"]
    chat_col = db.db["chats"]
    msg_query: dict = {}
    chat_query: dict = {}
    if start:
        msg_query["created_at"] = {"$gte": start}
        chat_query["created_at"] = {"$gte": start}

    total_messages = await msg_col.count_documents(msg_query)
    total_chats = await chat_col.count_documents(chat_query)

    return JSONResponse({
        **stats,
        "total_messages": total_messages,
        "total_chats": total_chats,
        "model_usage": model_share,
        "activity_chart": chart_data,
    })


@require_admin
async def analytics_tokens(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    group_by = request.query_params.get("group_by", "model")
    db = request.app.state.db

    query: dict = {"event_type": "chat_message"}
    if start or end:
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        query["created_at"] = date_filter

    group_field = {
        "model": "$details.model",
        "user": "$user_id",
        "day": {"$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}},
    }.get(group_by, "$details.model")

    pipeline = [
        {"$match": query},
        {"$group": {
            "_id": group_field,
            "prompt_tokens": {"$sum": {"$ifNull": ["$details.prompt_tokens", 0]}},
            "completion_tokens": {"$sum": {"$ifNull": ["$details.completion_tokens", 0]}},
            "requests": {"$sum": 1},
        }},
        {"$sort": {"requests": -1}},
    ]

    results = []
    cursor = await db.db.activity_events.aggregate(pipeline)
    async for doc in cursor:
        results.append({
            "group": str(doc["_id"] or "unknown"),
            "prompt_tokens": doc["prompt_tokens"],
            "completion_tokens": doc["completion_tokens"],
            "total_tokens": doc["prompt_tokens"] + doc["completion_tokens"],
            "requests": doc["requests"],
        })

    return JSONResponse({"data": results, "group_by": group_by})


@require_admin
async def analytics_response_times(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    db = request.app.state.db

    query: dict = {"event_type": "chat_message", "details.duration_ms": {"$exists": True}}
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
            "avg_ms": {"$avg": "$details.duration_ms"},
            "min_ms": {"$min": "$details.duration_ms"},
            "max_ms": {"$max": "$details.duration_ms"},
            "count": {"$sum": 1},
        }},
        {"$sort": {"count": -1}},
    ]

    results = []
    cursor = await db.db.activity_events.aggregate(pipeline)
    async for doc in cursor:
        results.append({
            "model": doc["_id"] or "unknown",
            "avg_ms": round(doc["avg_ms"], 1),
            "min_ms": doc["min_ms"],
            "max_ms": doc["max_ms"],
            "count": doc["count"],
        })

    return JSONResponse({"data": results})


@require_admin
async def analytics_user_flow(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    db = request.app.state.db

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
            "_id": {
                "mode": {"$ifNull": ["$details.mode", "chat"]},
                "model": {"$ifNull": ["$details.model", "unknown"]},
                "status": {"$ifNull": ["$details.status", "completed"]},
            },
            "count": {"$sum": 1},
        }},
        {"$sort": {"count": -1}},
    ]

    flows = []
    cursor = await db.db.activity_events.aggregate(pipeline)
    async for doc in cursor:
        flows.append({
            "mode": doc["_id"]["mode"],
            "model": doc["_id"]["model"],
            "status": doc["_id"]["status"],
            "count": doc["count"],
        })

    return JSONResponse({"flows": flows})


@require_admin
async def analytics_users(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    db = request.app.state.db

    query: dict = {}
    if start or end:
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        query["created_at"] = date_filter

    msg_pipeline = [
        {"$match": {**query}},
        {"$group": {
            "_id": "$user_id",
            "messages": {"$sum": 1},
            "last_active": {"$max": "$created_at"},
        }},
        {"$sort": {"messages": -1}},
        {"$limit": 50},
    ]
    msg_cursor = await db.db.messages.aggregate(msg_pipeline)
    user_stats_map: dict = {}
    async for doc in msg_cursor:
        uid = doc["_id"]
        user_stats_map[uid] = {
            "user_id": uid, "username": "", "messages": doc["messages"],
            "chats": 0, "last_active": doc["last_active"].isoformat() if doc.get("last_active") else "",
        }

    chat_pipeline = [
        {"$match": {**query}},
        {"$group": {"_id": "$user_id", "chats": {"$sum": 1}}},
    ]
    chat_cursor = await db.db.chats.aggregate(chat_pipeline)
    async for doc in chat_cursor:
        uid = doc["_id"]
        if uid in user_stats_map:
            user_stats_map[uid]["chats"] = doc["chats"]

    if user_stats_map:
        from bson import ObjectId
        user_ids = list(user_stats_map.keys())
        oids = []
        for uid in user_ids:
            try:
                oids.append(ObjectId(uid))
            except Exception:
                pass
        if oids:
            user_cursor = db.db.users.find({"_id": {"$in": oids}}, {"username": 1})
            async for doc in user_cursor:
                uid = str(doc["_id"])
                if uid in user_stats_map:
                    user_stats_map[uid]["username"] = doc.get("username", "")

    users = sorted(user_stats_map.values(), key=lambda u: u["messages"], reverse=True)
    return JSONResponse({"users": users})


@require_admin
async def analytics_activities(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    db = request.app.state.db
    limit = min(int(request.query_params.get("limit", "100")), 500)
    skip = int(request.query_params.get("skip", "0"))

    query: dict = {}
    if start or end:
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        query["created_at"] = date_filter

    total = await db.db.activity_events.count_documents(query)
    cursor = db.db.activity_events.find(query).sort("created_at", -1).skip(skip).limit(limit)

    events = []
    user_ids = set()
    async for doc in cursor:
        uid = doc.get("user_id", "")
        user_ids.add(uid)
        events.append({
            "id": str(doc["_id"]),
            "user_id": uid,
            "event_type": doc.get("event_type", ""),
            "details": doc.get("details", {}),
            "created_at": doc["created_at"].isoformat() if doc.get("created_at") else "",
        })

    username_map: dict[str, str] = {}
    if user_ids:
        from bson import ObjectId
        oids = []
        for uid in user_ids:
            try:
                oids.append(ObjectId(uid))
            except Exception:
                pass
        if oids:
            user_cursor = db.db.users.find({"_id": {"$in": oids}}, {"username": 1})
            async for doc in user_cursor:
                username_map[str(doc["_id"])] = doc.get("username", "")

    for e in events:
        e["username"] = username_map.get(e["user_id"], "")

    return JSONResponse({"events": events, "total": total})


routes = [
    Route("/api/admin/analytics", analytics_overview),
    Route("/api/admin/analytics/tokens", analytics_tokens),
    Route("/api/admin/analytics/response-times", analytics_response_times),
    Route("/api/admin/analytics/user-flow", analytics_user_flow),
    Route("/api/admin/analytics/users", analytics_users),
    Route("/api/admin/analytics/activities", analytics_activities),
]
