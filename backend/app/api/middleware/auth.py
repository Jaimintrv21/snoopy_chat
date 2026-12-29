from __future__ import annotations

import logging
from typing import Optional

from starlette.requests import Request
from starlette.responses import JSONResponse

from ...logging_config import user_id_var

log = logging.getLogger(__name__)

PUBLIC_PATHS = {
    "/api/auth/login",
    "/api/auth/signup",
    "/api/health",
    "/api/health/full",
}

PUBLIC_PREFIXES = (
    "/assets/",
    "/fonts/",
    "/icons/",
    "/images/",
)


async def get_current_user(request: Request) -> Optional[dict]:
    session_mgr = request.app.state.session_manager
    token = request.cookies.get(session_mgr.cookie_name)
    if not token:
        return None
    payload = session_mgr.verify_token(token)
    if not payload:
        return None
    return payload


def require_auth(func):
    async def wrapper(request: Request, *args, **kwargs):
        user = await get_current_user(request)
        if not user:
            return JSONResponse({"error": "Not authenticated"}, status_code=401)
        request.state.user = user
        user_id_var.set(user.get("uid", ""))
        return await func(request, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper


def require_admin(func):
    async def wrapper(request: Request, *args, **kwargs):
        user = await get_current_user(request)
        if not user:
            return JSONResponse({"error": "Not authenticated"}, status_code=401)
        if user.get("role") != "admin":
            return JSONResponse({"error": "Admin access required"}, status_code=403)
        request.state.user = user
        user_id_var.set(user.get("uid", ""))
        return await func(request, *args, **kwargs)
    wrapper.__name__ = func.__name__
    return wrapper
