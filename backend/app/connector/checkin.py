from __future__ import annotations

import html
import ipaddress
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

log = logging.getLogger(__name__)

HEARTBEAT_INTERVAL = 10
OFFLINE_THRESHOLD = 35  # 3 missed + margin
CODE_EXPIRY_HOURS = 24
MAX_EVENT_LENGTH = 500
MAX_EVENTS_PER_BEAT = 10


def _sanitize_string(s: str, max_len: int = 200) -> str:
    if not isinstance(s, str):
        return ""
    s = html.escape(s[:max_len])
    return re.sub(r"[^\x20-\x7E]", "", s)


def _sanitize_events(events: list) -> list[dict]:
    clean = []
    for ev in events[:MAX_EVENTS_PER_BEAT]:
        if not isinstance(ev, dict):
            continue
        clean.append({
            "level": _sanitize_string(str(ev.get("level", "info")), 10),
            "message": _sanitize_string(str(ev.get("message", "")), MAX_EVENT_LENGTH),
            "ts": datetime.now(timezone.utc).isoformat(),
        })
    return clean


def _is_private_ip(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_private
    except ValueError:
        return False


class CheckInListener:
    def __init__(self, connector_repo, pairing_code: str = ""):
        self._repo = connector_repo
        self._pairing_code = pairing_code or secrets.token_hex(6)
        self._code_created = datetime.now(timezone.utc)

    @property
    def pairing_code(self) -> str:
        return self._pairing_code

    def regenerate_code(self) -> str:
        self._pairing_code = secrets.token_hex(6)
        self._code_created = datetime.now(timezone.utc)
        return self._pairing_code

    def is_code_expired(self) -> bool:
        elapsed = (datetime.now(timezone.utc) - self._code_created).total_seconds()
        return elapsed > CODE_EXPIRY_HOURS * 3600

    async def handle_heartbeat(self, request: Request) -> JSONResponse:
        client_ip = request.client.host if request.client else ""

        if not _is_private_ip(client_ip):
            return JSONResponse({"error": "Only private IPs allowed"}, status_code=403)

        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "Invalid JSON"}, status_code=400)

        node_id = _sanitize_string(str(body.get("nodeId", "")), 64)
        name = _sanitize_string(str(body.get("name", "")), 100)
        ip = _sanitize_string(str(body.get("ip", "")), 45)
        port = int(body.get("port", 11436))
        code = _sanitize_string(str(body.get("code", "")), 20)
        token = _sanitize_string(str(body.get("token", "")), 128)
        parallel = int(body.get("parallel", 1))
        max_loaded = int(body.get("maxLoaded", 2))
        models = body.get("models", [])
        loaded = body.get("loaded", [])
        events = body.get("events", [])

        if ip and ip != client_ip:
            log.warning("IP mismatch: claimed %s, actual %s", ip, client_ip,
                        extra={"component": "connector", "event": "ip_mismatch"})
            return JSONResponse({"error": "IP mismatch"}, status_code=403)

        if not _is_private_ip(ip or client_ip):
            return JSONResponse({"error": "Only private IPs allowed"}, status_code=403)

        actual_ip = ip or client_ip

        if not isinstance(models, list):
            models = []
        models = [_sanitize_string(str(m), 100) for m in models[:50]]
        if not isinstance(loaded, list):
            loaded = []
        loaded = [_sanitize_string(str(m), 100) for m in loaded[:10]]
        clean_events = _sanitize_events(events if isinstance(events, list) else [])

        pc = await self._repo.get_by_ip(actual_ip)

        if pc is None:
            if self.is_code_expired():
                return JSONResponse({"status": "rejected"})

            if code != self._pairing_code:
                return JSONResponse({"status": "rejected"})

            pc = await self._repo.add_pc(
                name=name or f"PC-{actual_ip}",
                ip=actual_ip,
                port=port,
            )
            log.info("New PC checked in: %s (%s:%d)", pc.name, actual_ip, port,
                     extra={"component": "connector", "event": "pc_checkin_new"})
            return JSONResponse({"status": "pending"})

        if pc.status.value == "rejected":
            return JSONResponse({"status": "rejected"})

        if pc.status.value == "pending":
            return JSONResponse({"status": "pending"})

        if pc.status.value == "disabled":
            await self._repo.record_heartbeat(pc.id, models, loaded, clean_events)
            return JSONResponse({"status": "disabled"})

        if pc.token and token != pc.token:
            log.warning("Invalid token from %s", actual_ip,
                        extra={"component": "connector", "event": "bad_token"})
            return JSONResponse({"status": "rejected"})

        model_dicts = [
            {"name": m, "category": "chat", "max_instances": 1, "enabled": True, "current_load": 0}
            for m in models
        ]
        await self._repo.update_pc(pc.id, models=model_dicts)
        await self._repo.record_heartbeat(pc.id, models, loaded, clean_events)

        response: dict = {"status": "approved"}
        if pc.enabled:
            response["token"] = pc.token
            response["parallel"] = pc.parallel

        return JSONResponse(response)

    def create_app(self) -> Starlette:
        return Starlette(
            routes=[
                Route("/nodes/heartbeat", self.handle_heartbeat, methods=["POST"]),
            ],
        )
