from __future__ import annotations

import logging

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
    return JSONResponse({"connectors": [pc.to_dict() for pc in pcs]})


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
        return JSONResponse({"ok": True, "token": token})
    return JSONResponse({"error": "Failed to approve"}, status_code=400)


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

    result = {"reachable": False, "version": "", "models": [], "latency_ms": 0, "error": ""}

    try:
        import time
        start = time.monotonic()
        async with httpx.AsyncClient(timeout=5) as client:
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

        await repo.update_pc(pc_id, latency_ms=result["latency_ms"])

    except Exception as e:
        result["error"] = str(e)

    return JSONResponse(result)


routes = [
    Route("/api/connectors", list_connectors),
    Route("/api/connectors", add_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}", update_connector, methods=["PUT"]),
    Route("/api/connectors/{pc_id}/approve", approve_connector, methods=["POST"]),
    Route("/api/connectors/{pc_id}", remove_connector, methods=["DELETE"]),
    Route("/api/connectors/{pc_id}/test", test_connector, methods=["POST"]),
]
