from __future__ import annotations

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


async def health_full(request: Request) -> JSONResponse:
    app = request.app
    db = app.state.db
    registry = app.state.model_registry

    mongo_health = await db.health_check() if db.is_connected else {"status": "not_configured", "ok": False}

    models_status = await registry.get_status()
    has_models = models_status["total"] > 0

    hw = app.state.hardware_info
    hw_info = {
        "cpu": hw.cpu_name,
        "cores": hw.cpu_cores,
        "ram_mb": hw.ram_mb,
        "gpus": [{"name": g.name, "vram_mb": g.vram_mb} for g in hw.gpus],
        "tier": hw.tier,
    }

    all_ok = mongo_health.get("ok", False)

    return JSONResponse({
        "status": "ok" if all_ok else "degraded",
        "services": {
            "mongodb": mongo_health,
            "models": {
                "status": "available" if has_models else "no_models",
                "ok": has_models,
                **models_status,
            },
        },
        "hardware": hw_info,
    })


routes = [
    Route("/api/health", health_check),
    Route("/api/health/full", health_full),
]
