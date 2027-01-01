from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from pathlib import Path

from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, FileResponse
from starlette.routing import Route

from ..middleware.auth import require_auth, get_current_user

log = logging.getLogger(__name__)

AVATAR_DIR = Path(__file__).resolve().parents[4] / "data" / "avatars"
AVATAR_DIR.mkdir(parents=True, exist_ok=True)
MAX_AVATAR_SIZE = 2 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif", "image/webp": ".webp"}


class SignupRequest(BaseModel):
    username: str = Field(min_length=2, max_length=30)
    password: str = Field(min_length=6, max_length=128)
    first_name: str = Field(default="", max_length=50)
    surname: str = Field(default="", max_length=50)
    email: str = Field(default="", max_length=200)


class LoginRequest(BaseModel):
    username: str
    password: str


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class ProfileUpdateRequest(BaseModel):
    display_name: str = Field(default=None, max_length=100)
    first_name: str = Field(default=None, max_length=50)
    surname: str = Field(default=None, max_length=50)
    email: str = Field(default=None, max_length=200)
    avatar: str = Field(default=None, max_length=500)


async def signup(request: Request) -> JSONResponse:
    app = request.app
    user_repo = app.state.user_repo
    settings = app.state.app_settings

    if not settings.get("self_signup", True):
        user = await get_current_user(request)
        if not user or user.get("role") != "admin":
            return JSONResponse({"error": "Sign-up is disabled. Ask an admin to create your account."}, status_code=403)

    try:
        body = SignupRequest(**(await request.json()))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    existing = await user_repo.get_by_username(body.username)
    if existing:
        return JSONResponse({"error": "Username already taken"}, status_code=409)

    count = await user_repo.count_users()
    role = "admin" if count == 0 else "user"

    user_data = await user_repo.create_user(
        username=body.username,
        password=body.password,
        first_name=body.first_name,
        surname=body.surname,
        email=body.email,
        role=role,
    )

    await app.state.activity_log.record_event(
        user_data["id"], "signup",
        {"role": role, "ip": request.client.host if request.client else ""},
    )
    audit = getattr(app.state, "audit_log", None)
    if audit:
        await audit.record(user_data["id"], "signup", "user", user_data["id"],
                           details={"role": role},
                           ip=request.client.host if request.client else "")

    session_mgr = app.state.session_manager
    token = session_mgr.create_token(user_data["id"], role)
    csrf = session_mgr.create_csrf_token(token)

    response = JSONResponse({
        "user": user_data,
        "csrf_token": csrf,
        "is_first_user": role == "admin",
    })
    response.set_cookie(
        session_mgr.cookie_name,
        token,
        max_age=session_mgr.max_age,
        httponly=True,
        samesite="strict",
        secure=False,
        path="/",
    )
    return response


async def login(request: Request) -> JSONResponse:
    app = request.app
    user_repo = app.state.user_repo

    try:
        body = LoginRequest(**(await request.json()))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    failed = await user_repo.get_failed_attempts(body.username)
    if failed >= app.state.config.auth.max_wrong_tries:
        return JSONResponse({
            "error": f"Too many failed attempts. Wait {app.state.config.auth.lockout_seconds} seconds."
        }, status_code=429)

    user_doc = await user_repo.get_by_username(body.username)
    if not user_doc:
        await user_repo.record_login_attempt(body.username, False, request.client.host if request.client else "")
        return JSONResponse({"error": "Invalid username or password"}, status_code=401)

    from ...domain.models import UserStatus
    if user_doc.get("status") == UserStatus.BLOCKED.value:
        return JSONResponse({"error": "Account is blocked. Contact an admin."}, status_code=403)
    if user_doc.get("status") == UserStatus.SUSPENDED.value:
        sus_until = user_doc.get("suspended_until")
        if sus_until and sus_until > datetime.now(timezone.utc):
            return JSONResponse({"error": f"Account suspended until {sus_until.isoformat()}"}, status_code=403)

    import argon2
    hasher = argon2.PasswordHasher(type=argon2.Type.ID)
    try:
        hasher.verify(user_doc["password_hash"], body.password)
    except argon2.exceptions.VerifyMismatchError:
        await user_repo.record_login_attempt(body.username, False, request.client.host if request.client else "")
        return JSONResponse({"error": "Invalid username or password"}, status_code=401)

    await user_repo.clear_failed_attempts(body.username)
    await user_repo.update_user(user_doc["id"], last_login=datetime.now(timezone.utc))

    await app.state.activity_log.record_event(user_doc["id"], "login", {
        "ip": request.client.host if request.client else "",
    })
    audit = getattr(app.state, "audit_log", None)
    if audit:
        await audit.record(user_doc["id"], "login", "user", user_doc["id"],
                           ip=request.client.host if request.client else "")

    session_mgr = app.state.session_manager
    token = session_mgr.create_token(user_doc["id"], user_doc["role"])
    csrf = session_mgr.create_csrf_token(token)

    public_data = {k: v for k, v in user_doc.items() if k not in ("password_hash",)}

    response = JSONResponse({
        "user": public_data,
        "csrf_token": csrf,
        "temp_password": user_doc.get("temp_password", False),
    })
    response.set_cookie(
        session_mgr.cookie_name,
        token,
        max_age=session_mgr.max_age,
        httponly=True,
        samesite="strict",
        secure=False,
        path="/",
    )
    return response


@require_auth
async def logout(request: Request) -> Response:
    app = request.app
    user = request.state.user
    await app.state.activity_log.end_session(user["uid"])
    await app.state.activity_log.record_event(user["uid"], "logout")

    session_mgr = app.state.session_manager
    response = JSONResponse({"ok": True})
    response.delete_cookie(session_mgr.cookie_name, path="/")
    return response


@require_auth
async def me(request: Request) -> JSONResponse:
    user = request.state.user
    user_doc = await request.app.state.user_repo.get_user(user["uid"])
    if not user_doc:
        return JSONResponse({"error": "User not found"}, status_code=404)
    public = {k: v for k, v in user_doc.items() if k not in ("password_hash",)}
    return JSONResponse({"user": public})


@require_auth
async def update_profile(request: Request) -> JSONResponse:
    user = request.state.user
    try:
        body = ProfileUpdateRequest(**(await request.json()))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if updates:
        await request.app.state.user_repo.update_user(user["uid"], **updates)

    user_doc = await request.app.state.user_repo.get_user(user["uid"])
    public = {k: v for k, v in user_doc.items() if k not in ("password_hash",)}
    return JSONResponse({"user": public})


@require_auth
async def change_password(request: Request) -> JSONResponse:
    user = request.state.user
    try:
        body = PasswordChangeRequest(**(await request.json()))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    repo = request.app.state.user_repo
    valid = await repo.verify_password(user["uid"], body.current_password)
    if not valid:
        return JSONResponse({"error": "Current password is incorrect"}, status_code=400)

    await repo.set_password(user["uid"], body.new_password)
    if (await repo.get_user(user["uid"])).get("temp_password"):
        await repo.update_user(user["uid"], temp_password=False)

    return JSONResponse({"ok": True, "message": "Password changed"})


@require_auth
async def update_settings(request: Request) -> JSONResponse:
    user = request.state.user
    body = await request.json()
    allowed_keys = {"theme", "default_chat_model", "default_coding_model"}
    updates = {k: v for k, v in body.items() if k in allowed_keys}
    if updates:
        user_doc = await request.app.state.user_repo.get_user(user["uid"])
        settings = user_doc.get("settings", {})
        settings.update(updates)
        await request.app.state.user_repo.update_user(user["uid"], settings=settings)
    return JSONResponse({"ok": True})


@require_auth
async def upload_avatar(request: Request) -> JSONResponse:
    user = request.state.user
    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" not in content_type:
        return JSONResponse({"error": "Upload a file"}, status_code=400)

    form = await request.form()
    upload = form.get("avatar")
    if not upload:
        return JSONResponse({"error": "No file uploaded"}, status_code=400)

    file_type = getattr(upload, "content_type", "")
    if file_type not in ALLOWED_TYPES:
        return JSONResponse({"error": "Only JPG, PNG, GIF, and WebP files are allowed"}, status_code=400)

    data = await upload.read()
    if len(data) > MAX_AVATAR_SIZE:
        return JSONResponse({"error": "File too large (max 2 MB)"}, status_code=400)

    ext = ALLOWED_TYPES[file_type]
    for old in AVATAR_DIR.glob(f"{user['uid']}.*"):
        old.unlink()

    dest = AVATAR_DIR / f"{user['uid']}{ext}"
    dest.write_bytes(data)

    await request.app.state.user_repo.update_user(user["uid"], avatar=f"{user['uid']}{ext}")

    return JSONResponse({"ok": True, "avatar_url": f"/api/auth/avatar/{user['uid']}"})


@require_auth
async def delete_avatar(request: Request) -> JSONResponse:
    user = request.state.user
    for old in AVATAR_DIR.glob(f"{user['uid']}.*"):
        old.unlink()
    await request.app.state.user_repo.update_user(user["uid"], avatar="")
    return JSONResponse({"ok": True})


async def get_avatar(request: Request) -> Response:
    user_id = request.path_params["user_id"]
    for f in AVATAR_DIR.glob(f"{user_id}.*"):
        return FileResponse(str(f), media_type=f"image/{f.suffix[1:]}",
                            headers={"Cache-Control": "no-cache"})

    hue = int(hashlib.md5(user_id.encode()).hexdigest()[:2], 16)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
<rect width="128" height="128" rx="64" fill="hsl({hue}, 45%, 55%)"/>
<circle cx="64" cy="48" r="22" fill="hsl({hue}, 45%, 75%)"/>
<ellipse cx="64" cy="110" rx="38" ry="32" fill="hsl({hue}, 45%, 75%)"/>
</svg>'''
    return Response(content=svg, media_type="image/svg+xml",
                    headers={"Cache-Control": "no-cache"})


async def _avatar_dispatch(request: Request):
    if request.method == "DELETE":
        return await delete_avatar(request)
    return await upload_avatar(request)


routes = [
    Route("/api/auth/signup", signup, methods=["POST"]),
    Route("/api/auth/login", login, methods=["POST"]),
    Route("/api/auth/logout", logout, methods=["POST"]),
    Route("/api/auth/me", me),
    Route("/api/auth/profile", update_profile, methods=["PUT"]),
    Route("/api/auth/password", change_password, methods=["POST"]),
    Route("/api/auth/settings", update_settings, methods=["PUT"]),
    Route("/api/auth/avatar", _avatar_dispatch, methods=["POST", "DELETE"]),
    Route("/api/auth/avatar/{user_id}", get_avatar),
]
