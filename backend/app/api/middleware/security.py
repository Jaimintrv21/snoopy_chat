from __future__ import annotations

import logging
from urllib.parse import urlparse

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

log = logging.getLogger(__name__)


class CSPMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response


class CsrfMiddleware(BaseHTTPMiddleware):
    SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}

    async def dispatch(self, request: Request, call_next):
        if request.method in self.SAFE_METHODS:
            return await call_next(request)

        if request.url.path.startswith("/api/"):
            origin = request.headers.get("origin", "")
            host = request.headers.get("host", "")

            if origin:
                parsed = urlparse(origin)
                origin_host = parsed.netloc
                if origin_host != host:
                    log.warning("CSRF origin mismatch: origin=%s host=%s",
                               origin, host,
                               extra={"component": "auth", "event": "csrf_fail"})
                    return Response("Origin mismatch", status_code=403)

            session_mgr = request.app.state.session_manager
            cookie = request.cookies.get(session_mgr.cookie_name, "")
            csrf_header = request.headers.get("x-csrf-token", "")

            if cookie and csrf_header:
                if not session_mgr.verify_csrf(cookie, csrf_header):
                    return Response("Invalid CSRF token", status_code=403)

        return await call_next(request)
