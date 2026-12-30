from __future__ import annotations

import functools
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


async def _do_auth(request: Request) -> dict:
    user = await get_current_user(request)
    if not user:
        raise AuthenticationError()
    request.state.user = user
    user_id_var.set(user.get("uid", ""))
    return user


def require_auth(func_or_request):
    """Use as @require_auth decorator OR await require_auth(request)."""
    if isinstance(func_or_request, Request):
        return _do_auth(func_or_request)
    func = func_or_request
    @functools.wraps(func)
    async def wrapper(request: Request, *args, **kwargs):
        await _do_auth(request)
        return await func(request, *args, **kwargs)
    return wrapper


def require_admin(func_or_request):
    """Use as @require_admin decorator OR await require_admin(request)."""
    if isinstance(func_or_request, Request):
        async def _check():
            user = await _do_auth(func_or_request)
            if user.get("role") != "admin":
                raise AuthorizationError()
            return user
        return _check()
    func = func_or_request
    @functools.wraps(func)
    async def wrapper(request: Request, *args, **kwargs):
        user = await _do_auth(request)
        if user.get("role") != "admin":
            return JSONResponse({"error": "Admin access required"}, status_code=403)
        return await func(request, *args, **kwargs)
    return wrapper


class AuthorizationError(Exception):
    pass


class AuthenticationError(Exception):
    pass
