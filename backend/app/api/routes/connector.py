from __future__ import annotations

import logging
import time

import httpx
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_admin

log = logging.getLogger(__name__)


@require_admin
async def list_connectors(request: Request) -> JSONResponse:
    repo = request.app.state.connector_repo
    pcs = await repo.list_pcs()
    router = getattr(request.app.state, "model_router", None)
    result = []
    for pc in pcs:
        d = pc.to_dict()
        if router:
            d["active_slots"] = router.get_active_slots(pc.id)
        result.append(d)
    return JSONResponse({"connectors": result})


@require_admin
async def add_connector(request: Request) -> JSONResponse:
    body = await request.json()
    name = body.get("name", "").strip()
    ip = body.get("ip", "").strip()
    port = int(body.get("port", 11436))

    if not name or not ip:
        return JSONResponse({"error": "Name and IP are required"}, status_code=400)

    from ...domain.models.connector import ConnectorPC
    test_pc = ConnectorPC(ip=ip, port=port)
    if not test_pc.validate_ip():
        return JSONResponse({"error": "Only private IP addresses are allowed"}, status_code=400)

    repo = request.app.state.connector_repo
    existing = await repo.get_by_ip(ip)
    if existing:
        return JSONResponse({"error": "A connector with this IP already exists"}, status_code=409)

    pc = await repo.add_pc(name, ip, port)
    return JSONResponse(pc.to_dict(), status_code=201)


@require_admin
async def update_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    body = await request.json()
    repo = request.app.state.connector_repo

    allowed = {"name", "enabled", "parallel", "max_loaded", "models", "allowed_users"}
    updates = {k: v for k, v in body.items() if k in allowed}

    ok = await repo.update_pc(pc_id, **updates)
    return JSONResponse({"ok": ok})


@require_admin
async def approve_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    token = await repo.approve_pc(pc_id)
    if token:
        audit = getattr(request.app.state, "audit_log", None)
        if audit:
            user = getattr(request.state, "user", None)
            await audit.record(
                admin_id=user["_id"] if user else "",
                action="connector_approve",
                target_type="connector",
                target_id=pc_id,
                ip=request.client.host if request.client else "",
            )
        return JSONResponse({"ok": True, "token": token})
    return JSONResponse({"error": "Failed to approve"}, status_code=400)


@require_admin
async def reject_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.reject_pc(pc_id)
    return JSONResponse({"ok": ok})


@require_admin
async def disable_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.disable_pc(pc_id)
    return JSONResponse({"ok": ok})


@require_admin
async def enable_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.enable_pc(pc_id)
    return JSONResponse({"ok": ok})


@require_admin
async def drain_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.drain_pc(pc_id)
    router = getattr(request.app.state, "model_router", None)
    active = router.get_active_slots(pc_id) if router else []
    return JSONResponse({"ok": ok, "active_slots": len(active)})


@require_admin
async def undrain_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.undrain_pc(pc_id)
    return JSONResponse({"ok": ok})


@require_admin
async def remove_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.remove_pc(pc_id)
    return JSONResponse({"ok": ok})


@require_admin
async def test_connector(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    pc = await repo.get_pc(pc_id)
    if not pc:
        return JSONResponse({"error": "Connector not found"}, status_code=404)

    result = {
        "reachable": False, "version": "", "models": [],
        "latency_ms": 0, "tps": 0, "error": "",
    }

    try:
        start = time.monotonic()
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(f"{pc.endpoint}/api/tags")
            latency = (time.monotonic() - start) * 1000
            result["latency_ms"] = round(latency, 1)

            if resp.status_code == 200:
                result["reachable"] = True
                data = resp.json()
                result["models"] = [m["name"] for m in data.get("models", [])]

            ver_resp = await client.get(f"{pc.endpoint}/api/version")
            if ver_resp.status_code == 200:
                result["version"] = ver_resp.json().get("version", "")

            if result["models"]:
                test_model = result["models"][0]
                gen_start = time.monotonic()
                gen_resp = await client.post(
                    f"{pc.endpoint}/api/generate",
                    json={
                        "model": test_model,
                        "prompt": "Say hello in one sentence.",
                        "stream": False,
                        "options": {"num_predict": 20},
                    },
                    timeout=30,
                )
                gen_elapsed = time.monotonic() - gen_start
                if gen_resp.status_code == 200:
                    gen_data = gen_resp.json()
                    token_count = gen_data.get("eval_count", 0)
                    if gen_elapsed > 0 and token_count > 0:
                        result["tps"] = round(token_count / gen_elapsed, 1)

        await repo.update_pc(pc_id, latency_ms=result["latency_ms"])

    except Exception as e:
        result["error"] = str(e)

    return JSONResponse(result)


@require_admin
async def regenerate_code(request: Request) -> JSONResponse:
    checkin = getattr(request.app.state, "checkin_listener", None)
    if not checkin:
        return JSONResponse({"error": "Check-in listener not running"}, status_code=500)
    code = checkin.regenerate_code()
    return JSONResponse({"code": code})


@require_admin
async def get_pairing_info(request: Request) -> JSONResponse:
    checkin = getattr(request.app.state, "checkin_listener", None)
    import socket
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
    except Exception:
        local_ip = "127.0.0.1"
        hostname = "unknown"

    code = checkin.pairing_code if checkin else ""
    expired = checkin.is_code_expired() if checkin else True

    return JSONResponse({
        "hostname": hostname,
        "ip": local_ip,
        "port": 8765,
        "code": code,
        "code_expired": expired,
    })


@require_admin
async def revoke_token(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    ok = await repo.revoke_token(pc_id)
    return JSONResponse({"ok": ok})


@require_admin
async def connector_events(request: Request) -> JSONResponse:
    pc_id = request.path_params["pc_id"]
    repo = request.app.state.connector_repo
    pc = await repo.get_pc(pc_id)
    if not pc:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"events": pc.events})


@require_admin
async def router_status(request: Request) -> JSONResponse:
    router = getattr(request.app.state, "model_router", None)
    if not router:
        return JSONResponse({"active_slots": 0, "slots": []})
    return JSONResponse({
        "active_slots": router.active_count,
        "slots": router.get_active_slots(),
    })


routes = [
    Route("/api/connectors", list_connectors),
    Route("/api/connectors", add_connector, methods=["POST"]),
    Route("/api/connectors/pairing", get_pairing_info),
    Route("/api/connectors/pairing/regenerate", regenerate_code, methods=["POST"]),
    Route("/api/connectors/router", router_status),
    Route("/api/connectors/{pc_id}", update_connector, methods=["PUT"]),
    Route("/api/connectors/{pc_id}/approve", approve_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/reject", reject_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/enable", enable_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/disable", disable_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/drain", drain_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/undrain", undrain_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/revoke", revoke_token, methods=["POST"]),
    Route("/api/connectors/{pc_id}", remove_connector, methods=["DELETE"]),
    Route("/api/connectors/{pc_id}/test", test_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}/events", connector_events),
]
