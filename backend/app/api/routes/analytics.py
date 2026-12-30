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


routes = [
    Route("/api/admin/analytics", analytics_overview),
    Route("/api/admin/analytics/tokens", analytics_tokens),
    Route("/api/admin/analytics/response-times", analytics_response_times),
    Route("/api/admin/analytics/user-flow", analytics_user_flow),
]
