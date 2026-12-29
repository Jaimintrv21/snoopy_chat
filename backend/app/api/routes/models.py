from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from ..middleware.auth import require_auth, require_admin


@require_auth
async def list_models(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    status = await registry.get_status()
    return JSONResponse(status)


@require_auth
async def model_status(request: Request) -> JSONResponse:
    registry = request.app.state.model_registry
    status = await registry.get_status()
    online = await request.app.state.activity_log.get_online_users()

    return JSONResponse({
        "models": status,
        "online_users": len(set(u["user_id"] for u in online)),
        "online_details": online if request.state.user.get("role") == "admin" else [],
    })


@require_admin
async def set_category(request: Request) -> JSONResponse:
    body = await request.json()
    model_name = body.get("model", "")
    category = body.get("category", "")
    if category not in ("chat", "coding"):
        return JSONResponse({"error": "Category must be 'chat' or 'coding'"}, status_code=400)

    from ...domain.interfaces import ModelCategory
    registry = request.app.state.model_registry
    await registry.set_model_category(model_name, ModelCategory(category))
    return JSONResponse({"ok": True})


@require_auth
async def hardware_info(request: Request) -> JSONResponse:
    hw = request.app.state.hardware_info
    from ...hardware import recommend_models
    recs = recommend_models(hw)
    return JSONResponse({
        "hardware": {
            "cpu": hw.cpu_name,
            "cores": hw.cpu_cores,
            "threads": hw.cpu_threads,
            "ram_mb": hw.ram_mb,
            "gpus": [{"name": g.name, "vram_mb": g.vram_mb, "cuda": g.cuda_available} for g in hw.gpus],
            "tier": hw.tier,
            "disk_free_mb": hw.disk_free_mb,
        },
        "recommendations": [
            {"model": r.model_name, "quant": r.quantization, "size": r.param_size,
             "category": r.category, "reason": r.reason}
            for r in recs
        ],
    })


routes = [
    Route("/api/models", list_models),
    Route("/api/models/status", model_status),
    Route("/api/models/category", set_category, methods=["PUT"]),
    Route("/api/hardware", hardware_info),
]
