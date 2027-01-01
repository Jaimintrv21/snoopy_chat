from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from starlette.requests import Request
from starlette.responses import JSONResponse, Response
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
async def admin_overview(request: Request) -> JSONResponse:
    app = request.app
    activity = app.state.activity_log
    start, end = _parse_time_range(request)

    stats = await activity.get_stats(start, end)
    model_status = await app.state.model_registry.get_status()
    model_usage = await activity.get_model_usage(start, end)

    return JSONResponse({
        **stats,
        "models": model_status,
        "model_usage": model_usage,
    })


@require_admin
async def admin_users(request: Request) -> JSONResponse:
    app = request.app
    skip = int(request.query_params.get("skip", "0"))
    limit = int(request.query_params.get("limit", "50"))
    search = request.query_params.get("search", "")
    sort_by = request.query_params.get("sort_by", "created_at")
    sort_dir = int(request.query_params.get("sort_dir", "-1"))

    users, total = await app.state.user_repo.list_users(skip, limit, search, sort_by, sort_dir)
    return JSONResponse({"users": users, "total": total})


@require_admin
async def admin_create_user(request: Request) -> JSONResponse:
    body = await request.json()
    repo = request.app.state.user_repo

    username = body.get("username", "")
    password = body.get("password", "")
    role = body.get("role", "user")

    if not username or not password:
        return JSONResponse({"error": "Username and password required"}, status_code=400)
    if len(password) < 6:
        return JSONResponse({"error": "Password must be at least 6 characters"}, status_code=400)

    existing = await repo.get_by_username(username)
    if existing:
        return JSONResponse({"error": "Username taken"}, status_code=409)

    user = await repo.create_user(
        username=username,
        password=password,
        first_name=body.get("first_name", ""),
        surname=body.get("surname", ""),
        email=body.get("email", ""),
        role=role,
    )
    return JSONResponse(user, status_code=201)


@require_admin
async def admin_update_user(request: Request) -> JSONResponse:
    user_id = request.path_params["user_id"]
    body = await request.json()
    repo = request.app.state.user_repo

    allowed = {"role", "status", "first_name", "surname", "email", "suspended_until", "allowed_workspaces"}
    updates = {k: v for k, v in body.items() if k in allowed}

    if "suspended_until" in updates and updates["suspended_until"]:
        updates["suspended_until"] = datetime.fromisoformat(updates["suspended_until"])
        updates["status"] = "suspended"

    ok = await repo.update_user(user_id, **updates)

    if body.get("force_signout"):
        await request.app.state.activity_log.end_session(user_id)

    await request.app.state.activity_log.record_event(
        request.state.user["uid"], "admin_user_update",
        {"target_user": user_id, "changes": list(updates.keys())},
    )

    return JSONResponse({"ok": ok})


@require_admin
async def admin_reset_password(request: Request) -> JSONResponse:
    user_id = request.path_params["user_id"]
    body = await request.json()
    temp_password = body.get("password", "")
    if len(temp_password) < 6:
        return JSONResponse({"error": "Password must be at least 6 characters"}, status_code=400)

    repo = request.app.state.user_repo
    await repo.set_password(user_id, temp_password, temporary=True)

    await request.app.state.activity_log.record_event(
        request.state.user["uid"], "admin_reset_password",
        {"target_user": user_id},
    )
    audit = getattr(request.app.state, "audit_log", None)
    if audit:
        await audit.record(request.state.user["uid"], "reset_password", "user", user_id,
                           ip=request.client.host if request.client else "")
    return JSONResponse({"ok": True})


@require_admin
async def admin_delete_user(request: Request) -> JSONResponse:
    user_id = request.path_params["user_id"]
    body = await request.json()

    if body.get("confirm") != user_id:
        return JSONResponse({"error": "Confirmation required"}, status_code=400)

    if user_id == request.state.user["uid"]:
        return JSONResponse({"error": "Cannot delete yourself"}, status_code=400)

    repo = request.app.state.user_repo
    ok = await repo.delete_user(user_id)

    if ok:
        await request.app.state.activity_log.record_event(
            request.state.user["uid"], "admin_delete_user",
            {"target_user": user_id},
        )
        audit = getattr(request.app.state, "audit_log", None)
        if audit:
            await audit.record(request.state.user["uid"], "delete_user", "user", user_id,
                               ip=request.client.host if request.client else "")

    return JSONResponse({"ok": ok})


@require_admin
async def admin_models(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    models_list = []
    for key, m in registry._models.items():
        models_list.append({
            "name": m.name,
            "category": m.category.value if hasattr(m.category, "value") else str(m.category),
            "provider": m.provider,
            "pc_name": m.pc_name,
            "busy": m.busy,
            "current_user": m.current_user,
            "size_bytes": m.size_bytes,
            "parameter_count": getattr(m, "parameter_count", ""),
            "context_length": getattr(m, "context_length", 4096),
            "quantization": getattr(m, "quantization", ""),
            "instinct": getattr(m, "instinct", 1),
        })
    return JSONResponse({"models": models_list})


@require_admin
async def admin_set_instinct(request: Request) -> JSONResponse:
    body = await request.json()
    model_name = body.get("model", "")
    pc_name = body.get("pc_name", "main")
    instinct = int(body.get("instinct", 1))

    if not model_name:
        return JSONResponse({"error": "Model name required"}, status_code=400)
    if instinct < 1 or instinct > 10:
        return JSONResponse({"error": "Instinct must be 1-10"}, status_code=400)

    registry = request.app.state.model_registry
    await registry.set_instinct(model_name, pc_name, instinct)

    await request.app.state.activity_log.record_event(
        request.state.user["uid"], "admin_set_instinct",
        {"model": model_name, "pc": pc_name, "instinct": instinct},
    )
    return JSONResponse({"ok": True})


@require_admin
async def admin_settings(request: Request) -> JSONResponse:
    if request.method == "GET":
        return JSONResponse(request.app.state.app_settings)

    body = await request.json()
    allowed = {"self_signup", "home_network", "default_chat_model", "default_coding_model"}
    changes = {}
    for key in body:
        if key in allowed:
            request.app.state.app_settings[key] = body[key]
            changes[key] = body[key]
    audit = getattr(request.app.state, "audit_log", None)
    if audit and changes:
        await audit.record(request.state.user["uid"], "update_settings", "settings", "",
                           details=changes, ip=request.client.host if request.client else "")
    return JSONResponse({"ok": True})


@require_admin
async def admin_user_activity(request: Request) -> JSONResponse:
    user_id = request.path_params["user_id"]
    start, end = _parse_time_range(request)
    activity = request.app.state.activity_log

    active_time = await activity.get_active_time(user_id, start, end)
    user_activity = await activity.get_user_activity(user_id, start, end)

    chat_col = request.app.state.db.db["chats"]
    msg_col = request.app.state.db.db["messages"]

    chat_query: dict = {"user_id": user_id}
    if start:
        chat_query["created_at"] = {"$gte": start}

    total_chats = await chat_col.count_documents(chat_query)

    mode_pipeline = [
        {"$match": chat_query},
        {"$group": {"_id": "$mode", "count": {"$sum": 1}}},
    ]
    mode_counts: dict[str, int] = {}
    cursor = await chat_col.aggregate(mode_pipeline)
    async for doc in cursor:
        mode_counts[doc["_id"] or "chat"] = doc["count"]

    msg_query: dict = {"user_id": user_id}
    if start:
        msg_query["created_at"] = {"$gte": start}
    total_messages = await msg_col.count_documents(msg_query)

    return JSONResponse({
        "user_id": user_id,
        "active_time": active_time,
        "total_chats": total_chats,
        "total_messages": total_messages,
        "mode_split": mode_counts,
        "recent_events": user_activity.get("events", [])[:20],
    })


async def heartbeat(request: Request) -> JSONResponse:
    from ..middleware.auth import require_auth
    user = await require_auth(request)
    body = await request.json()
    session_id = body.get("session_id", "")
    tab_id = body.get("tab_id", "")

    activity = request.app.state.activity_log
    await activity.heartbeat(user["user_id"], session_id)
    if tab_id:
        await activity.record_heartbeat_tick(user["user_id"], session_id, tab_id)

    return JSONResponse({"ok": True})


@require_admin
async def admin_audit_log(request: Request) -> JSONResponse:
    audit = getattr(request.app.state, "audit_log", None)
    if not audit:
        return JSONResponse({"entries": [], "total": 0})

    skip = int(request.query_params.get("skip", "0"))
    limit = int(request.query_params.get("limit", "50"))
    admin_id = request.query_params.get("admin_id", "")
    action = request.query_params.get("action", "")
    start, end = _parse_time_range(request)

    entries, total = await audit.list_entries(skip, limit, admin_id, action, start, end)
    return JSONResponse({"entries": entries, "total": total})


@require_admin
async def admin_audit_export(request: Request) -> Response:
    audit = getattr(request.app.state, "audit_log", None)
    if not audit:
        return Response("", media_type="text/csv")

    start, end = _parse_time_range(request)
    csv_data = await audit.export_csv(start, end)
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="audit_log.csv"'},
    )


@require_admin
async def admin_activity_chart(request: Request) -> JSONResponse:
    start, end = _parse_time_range(request)
    interval = request.query_params.get("interval", "day")
    activity = request.app.state.activity_log
    chart_data = await activity.get_activity_chart(start, end, interval)
    return JSONResponse({"data": chart_data})


@require_admin
async def admin_privacy_notice(request: Request) -> JSONResponse:
    return JSONResponse({
        "notice": "The administrator can see: your username, name, email, role, "
                  "account status, sign-in times, active time (approximate to 30 seconds), "
                  "number of chats and messages, Chat vs Code mode split, and models used. "
                  "The administrator cannot see: your passwords, chat content, memory content, or files.",
    })


@require_admin
async def admin_memory_list(request: Request) -> JSONResponse:
    store = getattr(request.app.state, "memory_store", None)
    if not store or not store._driver:
        return JSONResponse({"memories": [], "total": 0, "available": False})

    skip = int(request.query_params.get("skip", "0"))
    limit = min(int(request.query_params.get("limit", "50")), 200)
    user_filter = request.query_params.get("user_id", "")

    async with store._driver.session() as session:
        where = "WHERE m.userId = $userId" if user_filter else ""
        params: dict = {"skip": skip, "limit": limit}
        if user_filter:
            params["userId"] = user_filter

        count_result = await session.run(
            f"MATCH (m:Memory) {where} RETURN count(m) as total", **params,
        )
        total_rec = await count_result.single()
        total = total_rec["total"] if total_rec else 0

        result = await session.run(
            f"""
            MATCH (m:Memory) {where}
            RETURN m ORDER BY m.createdAt DESC
            SKIP $skip LIMIT $limit
            """,
            **params,
        )
        memories = []
        async for record in result:
            n = record["m"]
            memories.append({
                "id": n["id"],
                "user_id": n.get("userId", ""),
                "content": n["content"],
                "source_chat_id": n.get("sourceChatId", ""),
                "created_at": n.get("createdAt", ""),
            })

    return JSONResponse({"memories": memories, "total": total, "available": True})


@require_admin
async def admin_memory_graph(request: Request) -> JSONResponse:
    store = getattr(request.app.state, "memory_store", None)
    if not store or not store._driver:
        return JSONResponse({"nodes": [], "edges": [], "available": False})

    user_filter = request.query_params.get("user_id", "")
    node_limit = min(int(request.query_params.get("limit", "100")), 500)

    async with store._driver.session() as session:
        where = "{userId: $userId}" if user_filter else ""
        params: dict = {"limit": node_limit}
        if user_filter:
            params["userId"] = user_filter

        nodes = []
        result = await session.run(
            f"MATCH (n {where}) RETURN n, labels(n) as labels LIMIT $limit", **params,
        )
        async for record in result:
            n = record["n"]
            lbls = record["labels"]
            node_type = "memory"
            if "Entity" in lbls:
                node_type = "entity"
            elif "ChatSummary" in lbls:
                node_type = "summary"
            nodes.append({
                "id": n.get("id", ""),
                "label": n.get("name", n.get("content", "")[:60]),
                "type": node_type,
                "entity_type": n.get("entityType", ""),
                "user_id": n.get("userId", ""),
            })

        edges = []
        result = await session.run(
            f"""
            MATCH (a {where})-[r]->(b)
            WHERE b.userId = a.userId
            RETURN a.id as source, b.id as target, type(r) as rel_type
            LIMIT $limit
            """,
            **params,
        )
        async for record in result:
            edges.append({
                "source": record["source"],
                "target": record["target"],
                "type": record["rel_type"],
            })

    return JSONResponse({"nodes": nodes, "edges": edges, "available": True})


@require_admin
async def admin_memory_stats(request: Request) -> JSONResponse:
    store = getattr(request.app.state, "memory_store", None)
    if not store or not store._driver:
        return JSONResponse({"available": False})

    async with store._driver.session() as session:
        mem_result = await session.run("MATCH (m:Memory) RETURN count(m) as c")
        mem_rec = await mem_result.single()
        ent_result = await session.run("MATCH (e:Entity) RETURN count(e) as c")
        ent_rec = await ent_result.single()
        rel_result = await session.run("MATCH ()-[r]->() RETURN count(r) as c")
        rel_rec = await rel_result.single()
        sum_result = await session.run("MATCH (s:ChatSummary) RETURN count(s) as c")
        sum_rec = await sum_result.single()
        user_result = await session.run("MATCH (m:Memory) RETURN DISTINCT m.userId as uid")
        users = [r["uid"] async for r in user_result]

    return JSONResponse({
        "available": True,
        "memories": mem_rec["c"] if mem_rec else 0,
        "entities": ent_rec["c"] if ent_rec else 0,
        "relationships": rel_rec["c"] if rel_rec else 0,
        "summaries": sum_rec["c"] if sum_rec else 0,
        "users": users,
    })


routes = [
    Route("/api/admin/overview", admin_overview),
    Route("/api/admin/users", admin_users),
    Route("/api/admin/users", admin_create_user, methods=["POST"]),
    Route("/api/admin/users/{user_id}", admin_update_user, methods=["PUT"]),
    Route("/api/admin/users/{user_id}/activity", admin_user_activity),
    Route("/api/admin/users/{user_id}/reset-password", admin_reset_password, methods=["POST"]),
    Route("/api/admin/users/{user_id}", admin_delete_user, methods=["DELETE"]),
    Route("/api/admin/models", admin_models),
    Route("/api/admin/models/instinct", admin_set_instinct, methods=["PUT"]),
    Route("/api/admin/settings", admin_settings, methods=["GET", "PUT"]),
    Route("/api/admin/audit", admin_audit_log),
    Route("/api/admin/audit/export", admin_audit_export),
    Route("/api/admin/activity-chart", admin_activity_chart),
    Route("/api/admin/privacy-notice", admin_privacy_notice),
    Route("/api/admin/memory", admin_memory_list),
    Route("/api/admin/memory/graph", admin_memory_graph),
    Route("/api/admin/memory/stats", admin_memory_stats),
    Route("/api/heartbeat", heartbeat, methods=["POST"]),
]
