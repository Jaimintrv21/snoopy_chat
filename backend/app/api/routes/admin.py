from __future__ import annotations

import logging
from datetime import datetime, timezone

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_admin

log = logging.getLogger(__name__)


@require_admin
async def admin_overview(request: Request) -> JSONResponse:
    app = request.app
    user_repo = app.state.user_repo
    activity = app.state.activity_log

    total_users, _ = await user_repo.list_users(limit=0)
    online = await activity.get_online_users()
    model_status = await app.state.model_registry.get_status()

    return JSONResponse({
        "total_users": await user_repo.count_users(),
        "online_now": len(set(u["user_id"] for u in online)),
        "models": model_status,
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

    return JSONResponse({"ok": ok})


@require_admin
async def admin_settings(request: Request) -> JSONResponse:
    if request.method == "GET":
        return JSONResponse(request.app.state.app_settings)

    body = await request.json()
    allowed = {"self_signup", "home_network", "default_chat_model", "default_coding_model"}
    for key in body:
        if key in allowed:
            request.app.state.app_settings[key] = body[key]
    return JSONResponse({"ok": True})


routes = [
    Route("/api/admin/overview", admin_overview),
    Route("/api/admin/users", admin_users),
    Route("/api/admin/users", admin_create_user, methods=["POST"]),
    Route("/api/admin/users/{user_id}", admin_update_user, methods=["PUT"]),
    Route("/api/admin/users/{user_id}/reset-password", admin_reset_password, methods=["POST"]),
    Route("/api/admin/users/{user_id}", admin_delete_user, methods=["DELETE"]),
    Route("/api/admin/settings", admin_settings, methods=["GET", "PUT"]),
]
