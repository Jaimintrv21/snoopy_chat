from __future__ import annotations

import csv
import io
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from ..middleware.auth import require_admin

log = logging.getLogger(__name__)


def _parse_time_range(request: Request) -> tuple[Optional[datetime], Optional[datetime]]:
    start_str = request.query_params.get("start", "")
    end_str = request.query_params.get("end", "")
    preset = request.query_params.get("preset", "")

    if preset:
        now = datetime.now(timezone.utc)
        presets = {
            "15m": timedelta(minutes=15),
            "1h": timedelta(hours=1),
            "24h": timedelta(hours=24),
            "7d": timedelta(days=7),
        }
        if preset in presets:
            return now - presets[preset], now
        if preset == "all":
            return None, None

    start = datetime.fromisoformat(start_str) if start_str else None
    end = datetime.fromisoformat(end_str) if end_str else None
    return start, end


@require_admin
async def log_entries(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    skip = int(request.query_params.get("skip", "0"))
    limit = min(int(request.query_params.get("limit", "100")), 500)
    level = request.query_params.get("level", "")
    component = request.query_params.get("component", "")
    user_id = request.query_params.get("user_id", "")
    event = request.query_params.get("event", "")
    search = request.query_params.get("search", "")
    request_id = request.query_params.get("request_id", "")
    sort_dir = int(request.query_params.get("sort_dir", "-1"))

    db = request.app.state.db
    col = db.db["logs"]

    query: dict = {}
    if level:
        if "," in level:
            query["level"] = {"$in": level.split(",")}
        else:
            query["level"] = level
    if component:
        query["component"] = component
    if user_id:
        query["user_id"] = user_id
    if event:
        query["event"] = event
    if request_id:
        query["request_id"] = request_id
    if search:
        query["message"] = {"$regex": search, "$options": "i"}
    if start or end:
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        query["timestamp"] = date_filter

    total = await col.count_documents(query)
    cursor = col.find(query).sort("timestamp", sort_dir).skip(skip).limit(limit)

    entries = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        if "timestamp" in doc and hasattr(doc["timestamp"], "isoformat"):
            doc["timestamp"] = doc["timestamp"].isoformat()
        entries.append(doc)

    return JSONResponse({"entries": entries, "total": total})


@require_admin
async def log_entry_detail(request: Request) -> JSONResponse:
    log_id = request.path_params["log_id"]
    db = request.app.state.db
    col = db.db["logs"]

    from bson import ObjectId
    try:
        doc = await col.find_one({"_id": ObjectId(log_id)})
    except Exception:
        doc = await col.find_one({"_id": log_id})

    if not doc:
        return JSONResponse({"error": "Log entry not found"}, status_code=404)

    doc["id"] = str(doc.pop("_id"))
    if "timestamp" in doc and hasattr(doc["timestamp"], "isoformat"):
        doc["timestamp"] = doc["timestamp"].isoformat()

    related = []
    if doc.get("request_id"):
        cursor = col.find({"request_id": doc["request_id"]}).sort("timestamp", 1).limit(50)
        async for rel in cursor:
            rel["id"] = str(rel.pop("_id"))
            if "timestamp" in rel and hasattr(rel["timestamp"], "isoformat"):
                rel["timestamp"] = rel["timestamp"].isoformat()
            related.append(rel)

    return JSONResponse({"entry": doc, "related": related})


@require_admin
async def log_errors_grouped(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    db = request.app.state.db
    col = db.db["logs"]

    match: dict = {"level": {"$in": ["Error", "Critical", "error", "critical", "ERROR", "CRITICAL"]}}
    if start or end:
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        match["timestamp"] = date_filter

    pipeline = [
        {"$match": match},
        {"$group": {
            "_id": {"component": "$component", "event": {"$ifNull": ["$event", "unknown"]}},
            "count": {"$sum": 1},
            "first_seen": {"$min": "$timestamp"},
            "last_seen": {"$max": "$timestamp"},
            "sample_message": {"$first": "$message"},
            "sample_id": {"$first": {"$toString": "$_id"}},
        }},
        {"$sort": {"count": -1}},
        {"$limit": 100},
    ]

    groups = []
    cursor = await col.aggregate(pipeline)
    async for doc in cursor:
        groups.append({
            "component": doc["_id"]["component"],
            "event": doc["_id"]["event"],
            "count": doc["count"],
            "first_seen": doc["first_seen"].isoformat() if hasattr(doc["first_seen"], "isoformat") else str(doc["first_seen"]),
            "last_seen": doc["last_seen"].isoformat() if hasattr(doc["last_seen"], "isoformat") else str(doc["last_seen"]),
            "sample_message": doc.get("sample_message", ""),
            "sample_id": doc.get("sample_id", ""),
        })

    return JSONResponse({"groups": groups})


@require_admin
async def log_acknowledge(request: Request) -> JSONResponse:
    log_id = request.path_params["log_id"]
    db = request.app.state.db
    col = db.db["logs"]

    from bson import ObjectId
    try:
        oid = ObjectId(log_id)
    except Exception:
        oid = log_id

    result = await col.update_one(
        {"_id": oid},
        {"$set": {"acknowledged": True, "acknowledged_by": request.state.user["uid"],
                  "acknowledged_at": datetime.now(timezone.utc)}},
    )
    return JSONResponse({"ok": result.modified_count > 0})


@require_admin
async def log_export(request: Request) -> Response:
    start, end = _parse_time_range(request)
    fmt = request.query_params.get("format", "csv")
    db = request.app.state.db
    col = db.db["logs"]

    query: dict = {}
    if start or end:
        date_filter: dict = {}
        if start:
            date_filter["$gte"] = start
        if end:
            date_filter["$lte"] = end
        query["timestamp"] = date_filter

    cursor = col.find(query).sort("timestamp", -1).limit(10000)
    entries = []
    async for doc in cursor:
        doc["id"] = str(doc.pop("_id"))
        if "timestamp" in doc and hasattr(doc["timestamp"], "isoformat"):
            doc["timestamp"] = doc["timestamp"].isoformat()
        entries.append(doc)

    if fmt == "json":
        return Response(
            content=json.dumps(entries, default=str),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="logs.json"'},
        )

    output = io.StringIO()
    fields = ["id", "timestamp", "level", "component", "event", "message", "user_id", "request_id"]
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for entry in entries:
        writer.writerow(entry)

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="logs.csv"'},
    )


@require_admin
async def log_unresolved_critical(request: Request) -> JSONResponse:
    db = request.app.state.db
    col = db.db["logs"]
    count = await col.count_documents({
        "level": {"$in": ["Critical", "critical", "CRITICAL"]},
        "acknowledged": {"$ne": True},
    })
    return JSONResponse({"unresolved_critical": count})


@require_admin
async def log_from_files(request: Request) -> JSONResponse:
    config = request.app.state.config
    log_dir = Path(config.log.dir)
    lines_limit = int(request.query_params.get("lines", "200"))

    entries = []
    if log_dir.exists():
        for log_file in sorted(log_dir.glob("*.jsonl"), reverse=True)[:3]:
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    all_lines = f.readlines()
                    for line in all_lines[-lines_limit:]:
                        try:
                            entries.append(json.loads(line.strip()))
                        except json.JSONDecodeError:
                            continue
            except Exception:
                continue

    return JSONResponse({"entries": entries[-lines_limit:]})


routes = [
    Route("/api/admin/logs", log_entries),
    Route("/api/admin/logs/errors", log_errors_grouped),
    Route("/api/admin/logs/export", log_export),
    Route("/api/admin/logs/unresolved", log_unresolved_critical),
    Route("/api/admin/logs/files", log_from_files),
    Route("/api/admin/logs/{log_id}", log_entry_detail),
    Route("/api/admin/logs/{log_id}/acknowledge", log_acknowledge, methods=["POST"]),
]
